# Mollie Payments API v2 via Direct Async `httpx`

We integrate Netherlands iDEAL checkout against Mollie's **Payments API v2** (`POST /v2/payments`, `method: "ideal"`, **iDEAL | Wero** co-branding) using a thin `httpx.AsyncClient` module instead of Mollie's deprecated Orders API or legacy `mollie-api-python` SDK, and we bypass Mollie completely for €0 fit-error reprints.

Orders shipped outside the Netherlands leave out `method`, because iDEAL needs a Dutch bank. Mollie then shows every payment method that is switched on in the dashboard.

## Considered Options

- **Mollie Orders API (`/v2/orders`)**: Officially deprecated by Mollie in favor of Payments API v2.
- **Legacy `mollie-api-python` (`4.0.0`)**: Synchronous (`requests`-based) and in maintenance mode, blocking FastAPI's async event loop.
- **New `mollie-api-py` (`1.12.1`)**: Viable async SDK, but unnecessary dependency churn for a 3-endpoint integration (`POST /v2/payments`, `GET /v2/payments/{id}`, optional refund).

## Consequences

- Classic `id=tr_...` webhooks carry no status or signature; the webhook handler must always fetch `GET /v2/payments/{id}`, return `200 OK` within 15 s (even for unknown IDs), and guard SQLite transitions idempotently alongside a return-page fallback lookup.
- Because iDEAL enforces a €0.01 minimum, €0 fit-error reprints are created directly in SQLite as paid linked child orders (`-R1`), avoiding Mollie's €0.32 transaction fee.
