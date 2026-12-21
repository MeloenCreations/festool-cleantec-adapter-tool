# Research: Mollie iDEAL API v2, Webhook Flow, and Python Integration

- **Ticket:** Wayfinder #9 — Research Mollie iDEAL API v2, webhook flow, and Python integration
- **Target Stack:** Dockerized Python FastAPI + SQLite backend (`apps.meloencreations.com/vacuum`)
- **Primary Sources Only:** Official Mollie API documentation (`docs.mollie.com`), Mollie pricing (`mollie.com`), and official Mollie Python SDK repositories/PyPI pages (`github.com/mollie/mollie-api-py`, `github.com/mollie/mollie-api-python`, `pypi.org`).

---

## Executive Summary

1. **Use Payments API v2 (`POST /v2/payments`) with `method: "ideal"`** — Mollie has **deprecated the Orders API**. Do not build an issuer/bank dropdown and do not pass `issuer`/`issuerId` (removed/ignored under **iDEAL 2.0**, mandatory since March 1, 2025). Update any custom checkout badges/copy to **iDEAL | Wero** (2026–2027 transition).
2. **Treat webhooks as the source of truth, never `redirectUrl`** — Classic Mollie webhooks send `POST` (`application/x-www-form-urlencoded`) with **only `id=tr_...`** (no status, no signature). Always fetch `GET /v2/payments/{id}`, respond `HTTP 200` within **15 seconds** (even for unknown IDs), make state transitions idempotent across retries (up to 10 attempts over ~26h), and handle the `redirectUrl`-before-webhook race condition with an idempotent fallback lookup.
3. **Bypass Mollie for €0 fit-error reprints; create a new payment for paid reprints** — iDEAL's minimum amount is `€0.01`, so €0 reprints must be created directly in SQLite. Wrong-measurement reprints (€9.95 + shipping) use a normal new payment linked via `metadata.parent_order_id`. Refunds (`POST /v2/payments/{id}/refunds`) cost €0.25 on top of the non-refundable €0.32 iDEAL fee (€0.57 total fee impact).
4. **Avoid legacy `mollie-api-python` in FastAPI** — `mollie-api-python` (`4.0.0`) is synchronous (`requests`-based) and in maintenance mode, superseded by Mollie's official async-capable **`mollie-api-py`** (`1.12.1`, `httpx` + Pydantic). For this shop's 3-endpoint footprint, **direct `httpx.AsyncClient` REST calls** are the cleanest recommendation, with `mollie-api-py` as the best SDK option if broader Mollie API coverage is later needed.

---

## 1. Creating a Netherlands iDEAL Payment (Payments API v2)

### Endpoint & Authentication
- **Endpoint:** `POST https://api.mollie.com/v2/payments` ([Create payment](https://docs.mollie.com/reference/create-payment))
- **Headers:**
  - `Authorization: Bearer <api_key>` (`test_...` for test mode, `live_...` for production) ([Testing](https://docs.mollie.com/overview/testing))
  - `Content-Type: application/json`
  - `Idempotency-Key: <uuid4>` *(strongly recommended)* — All `POST` endpoints accept an idempotency key cached for **1 hour** so safe retries after network timeouts do not create duplicate payments. Reusing the same key with different parameters or on another endpoint returns `400 Bad Request` ([API idempotency](https://docs.mollie.com/overview/api-idempotency)).

### Request Payload Parameters

```json
{
  "amount": {
    "currency": "EUR",
    "value": "16.95"
  },
  "method": "ideal",
  "description": "Vacuum Adapter #VAC-2026-0042",
  "redirectUrl": "https://apps.meloencreations.com/vacuum/orders/VAC-2026-0042/return?token=...",
  "cancelUrl": "https://apps.meloencreations.com/vacuum/orders/VAC-2026-0042/canceled",
  "webhookUrl": "https://apps.meloencreations.com/vacuum/api/webhooks/mollie",
  "metadata": {
    "order_id": "VAC-2026-0042",
    "order_type": "initial"
  },
  "locale": "nl_NL"
}
```

| Field | Required? | Specification & Shop Notes | Source |
|---|---|---|---|
| `amount.currency` | Yes | Must be `"EUR"` for iDEAL. | [iDEAL](https://docs.mollie.com/payments/ideal) |
| `amount.value` | Yes | Exact decimal **string** with 2 decimal places (e.g., `"16.95"`). Never pass a float. Minimum for iDEAL is `"0.01"`. | [Create payment](https://docs.mollie.com/reference/create-payment), [iDEAL](https://docs.mollie.com/payments/ideal) |
| `method` | No | Set `"ideal"` to go directly to iDEAL without Mollie's method-selection screen. Omit if you later enable multiple methods and want Mollie to render the chooser. | [Create payment](https://docs.mollie.com/reference/create-payment) |
| `description` | Yes | Shown on customer's bank statement and in Mollie exports. Absolute max **255 characters** (banks/methods truncate to their own shorter limits). Include your unique order number early in the string for reconciliation. | [Create payment](https://docs.mollie.com/reference/create-payment) |
| `redirectUrl` | Yes | Where the customer's browser returns after paying or aborting. Include an internal order reference (or unguessable order lookup token) so your return page knows which order to display. | [Create payment](https://docs.mollie.com/reference/create-payment) |
| `cancelUrl` | No | Optional separate URL if the customer explicitly cancels on the hosted page. | [Create payment](https://docs.mollie.com/reference/create-payment) |
| `webhookUrl` | No (in schema) | Strongly required in practice for backend fulfillment. Must be publicly reachable over the internet (`localhost` / private IPs fail with `422 Unprocessable Entity`). | [Create payment](https://docs.mollie.com/reference/create-payment), [Webhooks](https://docs.mollie.com/overview/webhooks) |
| `metadata` | No | Arbitrary JSON object/string up to **~1 KB**. Stored by Mollie and echoed back verbatim when fetching the payment via `GET /v2/payments/{id}`. Store `order_id` (and `parent_order_id` / `order_type` for reprints). | [Create payment](https://docs.mollie.com/reference/create-payment) |
| `locale` | No | Sets checkout UI language. Both `nl_NL` and `en_US` are valid; **`en_NL`** is also supported (English UI with Netherlands regional context). | [Create payment](https://docs.mollie.com/reference/create-payment) |

### Checkout Redirect Flow
`POST /v2/payments` returns a JSON resource containing:
- `id`: unique payment ID (`tr_...`) — persist this immediately on the SQLite order record before redirecting.
- `status`: `"open"`
- `expiresAt`: ISO 8601 timestamp (**15 minutes** after creation for iDEAL) ([Handling payment status](https://docs.mollie.com/payments/status-changes), [iDEAL](https://docs.mollie.com/payments/ideal)).
- `_links.checkout.href`: the unique hosted payment URL. Redirect the customer there (`HTTP 303 See Other` from server, or client-side redirect from SPA) ([Create payment](https://docs.mollie.com/reference/create-payment)).

### 21% Dutch VAT Handling: Payments API vs Orders API
- **Orders API is deprecated:** Mollie deprecated the standalone Orders API and moved order-line capabilities into the Payments API ([Migrating from Orders to Payments](https://docs.mollie.com/docs/migrating-from-orders-to-payments), [Orders API](https://docs.mollie.com/reference/v2/orders-api/get-order)). **Do not build new integrations on `/v2/orders`.**
- **Payments API v2 (`lines` optional for iDEAL):** For iDEAL payments, itemized `lines` (with `vatRate` and `vatAmount`) are **not required** (they are only mandatory for BNPL methods like Klarna, Riverty, or Billie) ([Migrating from Orders to Payments](https://docs.mollie.com/docs/migrating-from-orders-to-payments)).
- **Recommended shop approach:** Pass the VAT-inclusive gross total in `amount.value` (e.g., `"16.95"`) and store the 21% BTW breakdown (`subtotal_excl_vat`, `vat_rate = 21.00`, `vat_amount`, `total_incl_vat`) in SQLite for your own invoices and Dutch BTW bookkeeping.
- **If you optionally include `lines` on `POST /v2/payments`:**
  - `totalAmount` is **VAT-inclusive** and must equal `(unitPrice × quantity) - discountAmount`.
  - `vatRate` must be passed as a decimal string (`"21.00"`, not float `21`).
  - `vatAmount` must match Mollie's formula or Mollie returns `422 Unprocessable Entity` ([Migrating from Orders to Payments](https://docs.mollie.com/docs/migrating-from-orders-to-payments)):
    $$\text{vatAmount} = \text{totalAmount} \times \left(\frac{\text{vatRate}}{100 + \text{vatRate}}\right)$$
    For example, on `€16.95` at `21.00%`: `16.95 * (21 / 121) = 2.9417...` → `"2.94"`.

### 2024–2026 iDEAL 2.0 & Wero Changes
1. **iDEAL 2.0 (mandatory deadline March 1, 2025):**
   - Bank/issuer selection moved entirely off merchant checkouts onto the hosted iDEAL checkout page (which supports iDEAL profiles, QR codes, and auto-fill).
   - **Action for our shop:** Do **not** build a bank selection dropdown, do **not** fetch iDEAL issuers from the Methods API, and do **not** send the legacy `issuer` / `issuerId` parameter in `POST /v2/payments` (Mollie ignores it) ([iDEAL](https://docs.mollie.com/payments/ideal)).
2. **iDEAL → Wero Transition (2026–2027):**
   - **Phase 1 (Early 2026, co-branding):** iDEAL is co-branded as **iDEAL | Wero**. Existing `method: "ideal"` integrations continue working with no API method-name change, as Mollie handles routing automatically. If you display a payment badge/label in your custom frontend, use the official **iDEAL | Wero** branding.
   - **Phase 2 (Late 2026–2027, backend migration):** Underlying rails progressively migrate onto the European Payments Initiative (EPI) Wero platform.
   - **Standalone `method: "wero"`:** Mollie also supports pan-European `wero` (DE/FR/BE/NL, EUR, SEPA Instant). Note an important risk difference: unlike legacy guaranteed iDEAL, standalone Wero transactions can carry dispute/chargeback rights (up to 120 days depending on rail) — stick to `method: "ideal"` (iDEAL | Wero) for Dutch domestic checkout unless you expand across Europe.

---

## 2. Redirect Return Page vs Asynchronous Webhook Behavior

### Classic Webhooks (`webhookUrl`) vs Next-Gen Webhooks
Mollie offers two webhook models ([Webhooks](https://docs.mollie.com/overview/webhooks), [Next-gen Webhooks](https://docs.mollie.com/overview/next-gen-webhooks)):

| Aspect | Classic Webhooks (`webhookUrl` on payment) | Next-gen Webhooks (Account-level subscriptions) |
|---|---|---|
| **Configuration** | Passed per payment via `webhookUrl` | Configured in Mollie Dashboard or Webhooks API with event subscriptions (`payment.paid`, `refund.*`, etc.) |
| **HTTP Payload** | `application/x-www-form-urlencoded`: single field `id=tr_...` | JSON event envelope with entity ID and optional `_embedded` snapshot |
| **Authentication** | **No signature header.** Security comes from fetching authoritative state back via `GET /v2/payments/{id}` with your Bearer API key. | **`X-Mollie-Signature: sha256=<hex>`** HMAC-SHA256 over raw request body bytes using your signing secret ([Webhooks Best Practices](https://docs.mollie.com/overview/webhooks-best-practices)). |
| **Fit for this shop** | **Recommended default** — minimal setup, zero webhook-secret rotation, forces authoritative server-to-server `GET` fetch. | Useful later if you want account-wide event subscriptions or dedicated `refund.*` event routing. |

### Why You Must Always Fetch Back via `GET /v2/payments/{id}`
When Mollie POSTs `id=tr_d0b0E3EA3v` to your classic `webhookUrl`:
1. **No status is sent in the webhook body** by design to prevent spoofing ([Webhooks](https://docs.mollie.com/overview/webhooks)).
2. Your FastAPI webhook handler parses `id` from the form body (`Form(...)`) and immediately calls `GET https://api.mollie.com/v2/payments/{id}` using your Bearer API key ([Get payment](https://docs.mollie.com/reference/get-payment)).
3. The authoritative response provides:
   - `status`: current payment state
   - `paidAt`: ISO 8601 timestamp when paid
   - `metadata`: your `{order_id, order_type, ...}`
   - `amountRefunded` / `amountRemaining`: refund accounting
   - `details` (populated on completed iDEAL payments): `consumerName`, `consumerAccount` (IBAN), `consumerBic` ([Get payment](https://docs.mollie.com/reference/get-payment)).

### Exact Payment Statuses & Lifecycle
Per [Handling payment status](https://docs.mollie.com/payments/status-changes):

| Status | Meaning | Final? | Triggers Classic Webhook? | Expected for iDEAL? |
|---|---|---|---|---|
| `open` | Created; customer has not yet finished paying. | No | No | Yes (initial state) |
| `pending` | Payment process started, awaiting bank/provider settlement. | No | Yes (on transition) | Rare/transient |
| `authorized` | Funds reserved, awaiting capture/shipment (Cards/Klarna/Apple Pay). | No | Yes | No |
| `paid` | Payment succeeded — **safe to fulfill / queue 3D print**. | **Yes** | **Yes** | **Yes** |
| `failed` | Payment attempt failed (bank/provider error). | **Yes** | **Yes** | Yes |
| `canceled` | Customer explicitly canceled payment. | **Yes** | **Yes** | Yes |
| `expired` | Customer abandoned payment past expiry window (**15 min for iDEAL**). | **Yes** | **Yes** | Yes |

*(Note: After `paid`, refund events reaching `processing`, `refunded`, or `failed` also trigger the payment's `webhookUrl`.)*

### Redirect Return Page vs Webhook Race Condition
- **Never mark an order `paid` merely because the user hit `redirectUrl`** — a customer may close their browser before returning, lose connectivity, or tamper with URL query parameters ([Handling payment status](https://docs.mollie.com/payments/status-changes)).
- **The race condition:** Customers frequently land on `redirectUrl` milliseconds *before* Mollie's asynchronous webhook finishes updating SQLite.
- **Recommended handling in FastAPI:**
  1. Look up the order in SQLite using the order reference/token in `redirectUrl`.
  2. If the order is already in a terminal state (`paid`, `canceled`, `failed`, `expired`), render the corresponding status immediately.
  3. If the order is still `open` or `pending` and has a stored `mollie_payment_id`, perform a **synchronous server-side `GET /v2/payments/{id}`** and feed the result into the **exact same idempotent state-transition function** used by the webhook handler.
  4. If Mollie itself still reports `open` or `pending`, render a clean *"Confirming payment with your bank..."* state that polls your order-status endpoint briefly until the webhook completes.

### Timeout, Retry Schedule, Unknown IDs, and Idempotency
- **15-second timeout:** Your webhook endpoint must return a `2xx` HTTP status within **15 seconds**, or Mollie treats the attempt as failed ([Webhooks](https://docs.mollie.com/overview/webhooks)). Keep the handler fast (fetch payment + atomic SQLite update + enqueue background job for confirmation email / STL slicing).
- **Retry schedule:** On non-`2xx` responses or timeouts, Mollie retries up to **10 times over ~26 hours** (intervals: `1m`, `2m`, `4m`, `8m`, `16m`, `29m`, `1h`, `2h`, `22h`). If all 10 attempts fail, the endpoint is marked **blocked** in Mollie Dashboard and must be manually unblocked ([Webhooks](https://docs.mollie.com/overview/webhooks)).
- **Unknown IDs → Always return `HTTP 200 OK`:** If `id` does not exist in SQLite (or a test payment hits a live webhook, or a probe sends a fake ID), log a warning and return `200 OK`. Returning `404` causes Mollie to retry uselessly for 26 hours and lets attackers enumerate valid transaction IDs ([Webhooks](https://docs.mollie.com/overview/webhooks)).
- **Strict SQLite idempotency:** Because webhooks can be delivered more than once (and can race with the `redirectUrl` fallback check), guard transitions atomically in SQLite:
  ```sql
  UPDATE orders
  SET status = 'paid', paid_at = ?, updated_at = CURRENT_TIMESTAMP
  WHERE mollie_payment_id = ? AND status NOT IN ('paid', 'refunded');
  ```
  Only trigger downstream side effects (order confirmation email, production queue entry) when `cursor.rowcount == 1`.

---

## 3. Handling Reprints and Refunds

### Reprint Flow Comparison

| Scenario | Amount | Mollie Interaction | Recommended Implementation |
|---|---|---|---|
| **Fit-error reprint** (our tolerance / defect) | **€0.00** | **None — bypass Mollie completely** | Mollie iDEAL enforces a minimum of **€0.01** (`"0.01"` EUR) and cannot process €0 transactions ([iDEAL](https://docs.mollie.com/payments/ideal)). Create a child order directly in SQLite (`parent_order_id`, `order_type = "reprint_fit_error"`, `amount_eur = "0.00"`, `payment_method = "none"`, `status = "paid"` / `"queued"`) upon admin/support approval. Saves the €0.32 iDEAL fee. |
| **Wrong-measurement reprint** (customer error) | **€9.95 + shipping** | **New standalone `POST /v2/payments`** | Create a new order record in SQLite (`order_id = "VAC-...-R1"`, `parent_order_id = "VAC-..."`, `order_type = "reprint_measurement_error"`) and initiate a normal iDEAL payment with `amount.value` = `"<9.95 + shipping>"` (e.g., `"14.20"`), `description: "Reprint Adapter #VAC-...-R1"`, and `metadata: {"order_id": "...", "parent_order_id": "...", "order_type": "reprint_measurement_error"}`. Reuses the exact same checkout + webhook pipeline. |

### Refunds (`POST /v2/payments/{paymentId}/refunds`)
- **Endpoint:** `POST https://api.mollie.com/v2/payments/{paymentId}/refunds` ([Create payment refund](https://docs.mollie.com/reference/create-payment-refund))
- **Listing & canceling:**
  - List refunds: `GET /v2/payments/{paymentId}/refunds`
  - Cancel refund (only while `queued` or `pending`, within Mollie's default **2-hour** execution delay): `DELETE /v2/payments/{paymentId}/refunds/{refundId}`
- **Full & partial refunds:**
  - Minimum refund amount for iDEAL is `"0.01"` EUR ([Create payment refund](https://docs.mollie.com/reference/create-payment-refund)).
  - Maximum refundable balance is tracked on the Payment object as `amountRemaining` (EUR string). Partial refunds decrement `amountRemaining` dynamically ([Get payment](https://docs.mollie.com/reference/get-payment)).
  - Example request body:
    ```json
    {
      "amount": { "currency": "EUR", "value": "16.95" },
      "description": "Refund Order #VAC-2026-0042"
    }
    ```
- **Refund statuses:**
  - `queued`: Accepted, waiting for sufficient Mollie balance (*cancelable*).
  - `pending`: Ready for bank pickup during 2-hour delay (*cancelable*).
  - `processing`: In-flight at bank (*non-cancelable*).
  - `refunded`: Completed; funds sent to customer.
  - `failed`: Bank rejected refund (e.g., closed account); funds returned to your Mollie balance.
  - `canceled`: Canceled before processing.
- **Webhook behavior:** Mollie calls the parent payment's `webhookUrl` when a refund reaches `processing`, `refunded`, or `failed` (and emits dedicated `refund.*` events if using Next-gen Webhooks). Re-fetch `GET /v2/payments/{id}` to check `amountRefunded` and `amountRemaining`.
- **Unit-economics note (NL Pricing):** Standard Mollie Netherlands iDEAL fee is **€0.32** per successful transaction (non-refundable upon refund) plus a **€0.25** refund processing fee — a **€0.57** total fee cost on a refunded order ([Mollie Pricing](https://www.mollie.com/pricing)). Offering a €0 fit-error reprint avoids losing payment fees where appropriate.

---

## 4. Python Integration in FastAPI: Official SDKs vs Direct `httpx` & Local Testing

### Important Ecosystem Update (2025–2026): Two Official Mollie Python Packages

| Option | Package / Repo | Latest Version | Python Req | HTTP Layer & FastAPI Async Behavior | Maintenance Status |
|---|---|---|---|---|---|
| **Legacy SDK** | [`mollie-api-python`](https://pypi.org/project/mollie-api-python/) ([GitHub](https://github.com/mollie/mollie-api-python)) | `4.0.0` (Nov 2025) | `>= 3.10` | **Synchronous only** (`requests` + `requests-oauthlib`). Blocks FastAPI's `async def` event loop unless wrapped in `anyio.to_thread.run_sync()` or run in sync `def` routes. | **Maintenance mode** — no new API features; Mollie advises migrating to `mollie-api-py`. |
| **New Official SDK** | [`mollie-api-py`](https://pypi.org/project/mollie-api-py/) ([GitHub](https://github.com/mollie/mollie-api-py), [Migration](https://github.com/mollie/mollie-api-py/blob/main/MIGRATION.md)) | `1.12.1` | `>= 3.10` | **Native sync + async** (`httpx` + Pydantic). Every method has an `_async` variant (`client.payments.create_async(...)`) with `async with ClientSDK(...)`. Includes built-in retries, `Idempotency-Key`, and Next-gen webhook verification. | **Active official SDK** (Speakeasy-generated from Mollie's OpenAPI spec). |
| **Direct REST (`httpx`)** | `httpx` (already standard in FastAPI ecosystems) | `0.27+` / `0.28+` | `>= 3.8` | **Native async** via a single lifespan-managed `httpx.AsyncClient(base_url="https://api.mollie.com/v2", ...)`. Full control over timeouts, connection pooling, retries, and `Idempotency-Key`. | Zero SDK version churn; stable Mollie v2 REST contract. |

### Recommendation for `apps.meloencreations.com/vacuum`
1. **Do NOT use `mollie-api-python`** for a new FastAPI service — it is synchronous (`requests`) and in maintenance mode.
2. **Primary recommendation: Direct `httpx.AsyncClient` (~80 lines in a dedicated `mollie_client.py` module).**
   - This shop only needs **3 REST endpoints** (`POST /v2/payments`, `GET /v2/payments/{id}`, and optional `POST /v2/payments/{id}/refunds`).
   - Direct `httpx` avoids generated-SDK churn, gives explicit timeout/retry control (critical so webhook callbacks never exceed Mollie's 15s timeout), pairs cleanly with FastAPI's `lifespan` connection pool, and is trivially testable with `httpx.MockTransport` or `respx`.
3. **Runner-up: `mollie-api-py`** if you plan to expand into Subscriptions, Payment Links, Sales Invoices, or Next-gen Webhooks and want full pre-built Pydantic models.
   ```python
   import mollie
   from mollie import ClientSDK

   async with ClientSDK(security=mollie.Security(api_key=settings.mollie_api_key)) as client:
       payment = await client.payments.create_async(
           payment_request={
               "amount": {"currency": "EUR", "value": "16.95"},
               "method": "ideal",
               "description": f"Vacuum Adapter #{order_id}",
               "redirect_url": redirect_url,
               "webhook_url": webhook_url,
               "metadata": {"order_id": order_id},
               "locale": "nl_NL",
           },
           idempotency_key=idempotency_key,
       )
   ```

### Test Mode (`test_...`) & Localhost Webhook Testing
- **Test API key workflow:** Obtain your `test_...` API key from the Mollie Dashboard ([Testing](https://docs.mollie.com/overview/testing)). Creating a payment with `test_...` returns a test checkout URL where you manually select `Paid`, `Open`, `Failed`, `Canceled`, or `Expired` on Mollie's test screen. Submitting that screen fires real webhooks to your `webhookUrl` and redirects to your `redirectUrl`, letting you exercise the entire production code path with zero real money.
- **`localhost` pitfall (`422 Unprocessable Entity`):** Even in test mode, Mollie validates that `webhookUrl` is publicly reachable and rejects `http://localhost:...`, `127.0.0.1`, or private Docker IPs with `HTTP 422` ([Webhooks](https://docs.mollie.com/overview/webhooks)).
- **Local development & CI testing patterns:**
  1. **End-to-end local webhook testing:** Expose your local FastAPI container with **Cloudflare Tunnel** (`cloudflared tunnel --url http://localhost:8000`) or **ngrok** (`ngrok http 8000`), and configure `MOLLIE_WEBHOOK_BASE_URL` via env var to the tunnel's public HTTPS URL.
  2. **Automated unit/integration tests (no network/tunnel):** Mock Mollie HTTP calls with `httpx.MockTransport` (or `respx`) and test the webhook endpoint directly by POSTing `data={"id": "tr_test123"}` (`application/x-www-form-urlencoded`) via FastAPI's `TestClient` / `AsyncClient` — verifying idempotency on duplicate POSTs, `200 OK` on unknown IDs, and the `redirectUrl`-before-webhook race condition.
  3. **Optional fallback when running locally without a tunnel:** Omit `webhookUrl` in dev-only mode (it is optional in the API schema) and let the `redirectUrl` fallback `GET /v2/payments/{id}` transition the local SQLite order. Keep `webhookUrl` strictly required in staging/production config.

---

## Primary Sources Cited

- Mollie API Reference — Create payment: https://docs.mollie.com/reference/create-payment
- Mollie API Reference — Get payment: https://docs.mollie.com/reference/get-payment
- Mollie API Reference — Create payment refund: https://docs.mollie.com/reference/create-payment-refund
- Mollie API Reference — Orders API (deprecated): https://docs.mollie.com/reference/v2/orders-api/get-order
- Mollie Docs — Migrating from Orders to Payments: https://docs.mollie.com/docs/migrating-from-orders-to-payments
- Mollie Docs — iDEAL payment method & iDEAL 2.0: https://docs.mollie.com/payments/ideal
- Mollie Docs — Handling payment status & changes: https://docs.mollie.com/payments/status-changes
- Mollie Docs — Classic Webhooks: https://docs.mollie.com/overview/webhooks
- Mollie Docs — Next-gen Webhooks: https://docs.mollie.com/overview/next-gen-webhooks
- Mollie Docs — Webhooks Best Practices: https://docs.mollie.com/overview/webhooks-best-practices
- Mollie Docs — API Idempotency: https://docs.mollie.com/overview/api-idempotency
- Mollie Docs — Testing your integration: https://docs.mollie.com/overview/testing
- Mollie Pricing (NL iDEAL & refund fees): https://www.mollie.com/pricing
- Official new Python SDK (`mollie-api-py`): https://github.com/mollie/mollie-api-py | https://pypi.org/project/mollie-api-py/ | https://github.com/mollie/mollie-api-py/blob/main/MIGRATION.md
- Legacy Python SDK (`mollie-api-python`): https://github.com/mollie/mollie-api-python | https://pypi.org/project/mollie-api-python/
