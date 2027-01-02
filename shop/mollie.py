"""Direct async httpx client for Mollie Payments API v2 (ADR-0002).

Uses `POST /v2/payments` (`method: "ideal"` for Dutch orders, no issuer dropdown under iDEAL 2.0 / Wero;
no method for other countries, so Mollie lists every method switched on in the dashboard)
and `GET /v2/payments/{id}` for authoritative webhook and return-page verification.
"""

from __future__ import annotations

from typing import Any

import httpx


class MollieError(RuntimeError):
    """Raised when Mollie Payments API returns an error."""


class MollieClient:
    BASE_URL = "https://api.mollie.com/v2"

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.api_key = api_key
        self._transport = transport
        self._timeout = timeout

    def _client(self) -> httpx.AsyncClient:
        if not self.api_key:
            raise MollieError("MOLLIE_API_KEY is not configured.")
        return httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
            },
            timeout=self._timeout,
            transport=self._transport,
        )

    async def create_payment(
        self,
        *,
        amount_cents: int,
        description: str,
        redirect_url: str,
        webhook_url: str | None,
        metadata: dict[str, Any],
        locale: str,
        idempotency_key: str,
        method: str | None = "ideal",
        cancel_url: str | None = None,
    ) -> dict[str, Any]:
        if amount_cents < 1:
            raise MollieError("Mollie minimum amount is €0.01; bypass Mollie for €0 reprints.")
        payload: dict[str, Any] = {
            "amount": {"currency": "EUR", "value": f"{amount_cents / 100:.2f}"},
            "description": description[:255],
            "redirectUrl": redirect_url,
            "metadata": metadata,
            "locale": locale,
        }
        if method:
            payload["method"] = method
        if webhook_url:
            payload["webhookUrl"] = webhook_url
        if cancel_url:
            payload["cancelUrl"] = cancel_url

        async with self._client() as client:
            resp = await client.post(
                "/payments",
                json=payload,
                headers={"Idempotency-Key": idempotency_key},
            )
        if resp.status_code >= 400:
            raise MollieError(f"Mollie create payment failed ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        checkout_href = data.get("_links", {}).get("checkout", {}).get("href")
        if not data.get("id") or not checkout_href:
            raise MollieError("Mollie response missing payment id or checkout link.")
        return {"id": data["id"], "status": data.get("status", "open"), "checkout_url": checkout_href, "raw": data}

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        async with self._client() as client:
            resp = await client.get(f"/payments/{payment_id}")
        if resp.status_code == 404:
            return {"id": payment_id, "status": "unknown", "found": False}
        if resp.status_code >= 400:
            raise MollieError(f"Mollie get payment failed ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        data["found"] = True
        return data
