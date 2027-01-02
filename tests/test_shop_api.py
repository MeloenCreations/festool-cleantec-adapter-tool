#!/usr/bin/env python3
"""End-to-end HTTP seam tests for Slices 3, 4, 5, and Brief Section 9 Acceptance Checks."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import html
import json
import struct
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shop import domain  # noqa: E402
from shop.app import create_app  # noqa: E402
from shop.config import Settings  # noqa: E402
from shop.mailer import Mailer, render_confirmation_email  # noqa: E402
from shop.mollie import MollieClient  # noqa: E402


def _fake_binary_stl(triangles: int = 4) -> bytes:
    return b"FakeBinarySTL".ljust(80, b"\x00") + struct.pack("<I", triangles) + (b"\x00" * 50 * triangles)


def _basic_auth(user: str, pw: str) -> dict[str, str]:
    token = base64.b64encode(f"{user}:{pw}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


class ShopEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name) / "data"
        self.mollie_payments: dict[str, dict] = {}
        self.mollie_create_calls: list[dict] = []
        self.pdok_calls: list[str] = []
        self.render_calls: list[Path] = []
        self.fail_next_renders = 0

        def pdok_handler(request: httpx.Request) -> httpx.Response:
            self.pdok_calls.append(str(request.url))
            q = request.url.params.get("q", "").upper()
            if "2571AG" in q and "495" in q:
                return httpx.Response(
                    200,
                    json={
                        "response": {
                            "docs": [
                                {
                                    "straatnaam": "Loosduinseweg",
                                    "woonplaatsnaam": "'s-Gravenhage",
                                    "postcode": "2571AG",
                                    "huisnummer": 495,
                                    "huisletter": "A",
                                }
                            ]
                        }
                    },
                )
            return httpx.Response(200, json={"response": {"docs": []}})

        def mollie_handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and request.url.path == "/v2/payments":
                body = json.loads(request.content.decode("utf-8"))
                self.mollie_create_calls.append(body)
                pid = f"tr_test_{len(self.mollie_create_calls)}"
                rec = {
                    "id": pid,
                    "status": "open",
                    "amount": body["amount"],
                    "metadata": body.get("metadata", {}),
                    "_links": {"checkout": {"href": f"https://www.mollie.com/checkout/{pid}"}},
                }
                self.mollie_payments[pid] = rec
                return httpx.Response(201, json=rec)
            if request.method == "GET" and request.url.path.startswith("/v2/payments/"):
                pid = request.url.path.rsplit("/", 1)[-1]
                rec = self.mollie_payments.get(pid)
                if rec is None:
                    return httpx.Response(404, json={"status": 404, "title": "Not Found"})
                return httpx.Response(200, json=rec)
            return httpx.Response(400, json={"error": "unexpected"})

        def fake_renderer(scad_text: str, dest: Path) -> str:
            self.render_calls.append(dest)
            if self.fail_next_renders > 0:
                self.fail_next_renders -= 1
                raise RuntimeError("Simulated OpenSCAD failure")
            dest.write_bytes(_fake_binary_stl(6))
            return "Top level object is a 3D object (manifold):\n  Status: NoError\n"

        pw_hash = "sha256:" + hashlib.sha256(b"secret-bench-pw").hexdigest()
        self.settings = Settings(
            base_path="/vacuum",
            public_base_url="https://apps.meloencreations.com",
            data_dir=self.data_dir,
            mollie_api_key="test_fakekey",
            admin_username="workshop",
            admin_password_hash=pw_hash,
            worker_api_token="test-worker-secret",
            shop_company_name="MeloenCreations",
            shop_kvk="12345678",
            shop_btw_id="NL123456789B01",
            shop_address="Utrecht, Nederland",
            shop_support_email="support@meloencreations.com",
            stl_rate_limit_per_hour=2,
            start_background_worker=False,
        )
        self.mollie = MollieClient("test_fakekey", transport=httpx.MockTransport(mollie_handler))
        self.mailer = Mailer(self.settings)
        self.app = create_app(
            self.settings,
            mollie_client=self.mollie,
            mailer=self.mailer,
            stl_renderer=fake_renderer,
            pdok_transport=httpx.MockTransport(pdok_handler),
        )
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _order_payload(self, **cfg_overrides) -> dict:
        cfg = domain.config_from_preset("tube-32-to-35", lang="nl").to_dict()
        cfg.update(cfg_overrides)
        return {
            "configuration": cfg,
            "quantity": 1,
            "customer_name": "Piet de Vries",
            "customer_email": "piet@example.nl",
            "street": "Werkplaatslaan",
            "house_number": "14",
            "postal_code": "3511 AB",
            "city": "Utrecht",
        }

    def _open_all_countries(self) -> None:
        opened = {code: {**rate, "paused": False} for code, rate in domain.SHIPPING_COUNTRIES.items()}
        patcher = mock.patch.dict(domain.SHIPPING_COUNTRIES, opened)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_paused_countries_cannot_be_ordered_to_or_advertised(self):
        paused = {"GB", "US"}
        self.assertEqual(set(domain.SHIPPING_COUNTRIES) - set(domain.open_countries()), paused)
        for code, rate in domain.SHIPPING_COUNTRIES.items():
            payload = {**self._order_payload(), "country": code, "postal_code": rate["postcode_example"], "state": "TX"}
            r = self.client.post("/vacuum/api/orders", json=payload)
            self.assertEqual(r.status_code, 422 if code in paused else 200, code)
        self.assertIn("Wij verzenden nog niet naar dit land, wel naar alle EU-landen.", r.json()["detail"][0])
        for path in ("/", "/voorwaarden", "/adapters", "/contact"):
            page = self.client.get(f"/vacuum{path}?lang=en").text
            self.assertIn("ll EU countries" if path != "/" else '"CY"', page)
            for hidden in ('"US"', "United States", "United Kingdom", "Northern Ireland"):
                self.assertNotIn(hidden, page, path)
        self._open_all_countries()
        terms = self.client.get("/vacuum/voorwaarden?lang=en").text
        for shown in ("United States", "20% UK VAT", "Northern Ireland"):
            self.assertIn(shown, terms)

    def test_order_shipped_to_belgium_and_germany(self):
        self._open_all_countries()
        abroad = {"street": "Meir", "house_number": "14 bus 3", "postal_code": "2000", "city": "Antwerpen", "country": "BE"}
        created = self.client.post("/vacuum/api/orders", json={**self._order_payload(), **abroad})
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(created.json()["total_cents"], 1695 + 1095)
        payment = self.mollie_create_calls[-1]
        self.assertNotIn("method", payment)  # Mollie shows its own list; iDEAL needs a Dutch bank
        self.assertEqual(payment["locale"], "nl_BE")
        oid, token = created.json()["order_id"], created.json()["public_token"]
        order = self.app.state.store.get_order(oid)
        self.assertEqual((order["country"], order["shipping_cents"]), ("BE", 1095))

        _, plain, html_body = render_confirmation_email(order, self.settings)
        for text in (plain, html_body, self.client.get(f"/vacuum/orders/{oid}?token={token}").text):
            self.assertIn("België", text)
            self.assertNotIn("Antwerpen, Nederland", text)
        slip = self.client.get(f"/vacuum/admin/orders/{oid}/packing-slip", headers=_basic_auth("workshop", "secret-bench-pw"))
        self.assertIn("Belgium", slip.text)

        # The reprint of a wrong measurement goes back to the same country at that country's rate
        reprint = self.client.post(
            f"/vacuum/admin/orders/{oid}/reprint",
            data={"reprint_type": "reprint_measurement_error"},
            headers=_basic_auth("workshop", "secret-bench-pw"),
        )
        self.assertEqual(reprint.json()["total_cents"], 995 + 1095)
        self.assertNotIn("method", self.mollie_create_calls[-1])
        self.assertEqual(self.app.state.store.get_order(reprint.json()["order_id"])["country"], "BE")

        # €52.80 of adapters ships free in the Netherlands but not in Germany; €76.70 does
        germany = {"postal_code": "10115", "city": "Berlin", "country": "DE"}
        for qty, shipping in ((4, 1095), (6, 0)):
            r = self.client.post("/vacuum/api/orders", json={**self._order_payload(), **germany, "quantity": qty})
            self.assertEqual(r.json()["total_cents"], 1695 + (qty - 1) * 1195 + shipping)

        # A free shipping code also covers the higher rate abroad
        self._discount("GRATISPOST", "shipping")
        r = self.client.post("/vacuum/api/orders", json={**self._order_payload(), **germany, "discount_code": "GRATISPOST"})
        self.assertEqual(r.json()["total_cents"], 1695)

        # Wrong postcode format for the country, and a country the shop does not ship to
        calls = len(self.mollie_create_calls)
        for bad in ({**germany, "postal_code": "3511 AB"}, {**germany, "country": "CH"}):
            r = self.client.post("/vacuum/api/orders", json={**self._order_payload(), **bad})
            self.assertEqual(r.status_code, 422)
        self.assertIn("alle EU-landen, het Verenigd Koninkrijk en de Verenigde Staten", r.json()["detail"][0])
        self.assertEqual(len(self.mollie_create_calls), calls)

    def test_order_shipped_to_uk_and_usa(self):
        self._open_all_countries()
        def order(**kw):
            return self.client.post("/vacuum/api/orders", json={**self._order_payload(lang="en"), **kw})

        uk = {"street": "Baker Street", "house_number": "221B", "postal_code": "nw1 6xe", "city": "London", "country": "GB"}
        r = order(**uk)
        self.assertEqual(r.status_code, 200, r.text)
        stored = self.app.state.store.get_order(r.json()["order_id"])
        # The same €16.95 + €14.95, with 20% UK VAT inside instead of 21% Dutch VAT
        self.assertEqual((stored["total_cents"], stored["vat_cents"]), (3190, 532))
        self.assertEqual(self.mollie_create_calls[-1]["locale"], "en_GB")
        _, plain, html_body = render_confirmation_email(stored, self.settings)
        for text in (plain, html_body):
            self.assertIn("incl. 20% UK VAT: €5.32", text)
            self.assertIn("221B Baker Street", text)
        # Above £135 the buyer would face import VAT at the door, so large orders go through contact
        r = order(**uk, quantity=13)
        self.assertEqual(r.status_code, 422)
        self.assertIn("€150.00", r.json()["detail"][0])
        self.assertEqual(order(**{**uk, "postal_code": "BT1 5GS"}).status_code, 422)  # Northern Ireland

        us = {"street": "Congress Ave", "house_number": "1400", "postal_code": "78701", "city": "Austin", "country": "US"}
        self.assertEqual(order(**us).status_code, 422)  # no state
        r = order(**us, state="tx", quantity=6)  # never free
        stored = self.app.state.store.get_order(r.json()["order_id"])
        self.assertEqual((stored["total_cents"], stored["vat_cents"]), (1695 + 5 * 1195 + 2495, 0))
        _, plain, _ = render_confirmation_email(stored, self.settings)
        self.assertIn("1400 Congress Ave\nAustin, TX 78701, United States", plain)
        self.assertIn("import duties included, no VAT", plain)

    def test_english_is_default_and_dutch_is_opt_in(self) -> None:
        origin = self.settings.public_base_url.rstrip("/") + "/vacuum"
        paths = ("/", "/adapters", "/meetgids", "/blog", "/contact", "/voorwaarden", "/retour-en-pasgarantie", "/privacy")
        for path in paths:
            for query, lang in (("", "en"), ("?lang=en", "en"), ("?lang=de", "en"), ("?lang=nl", "nl")):
                resp = self.client.get(f"/vacuum{path}{query}", headers={"Accept-Language": "nl-NL,nl"})
                self.assertIn(f'<html lang="{lang}">', resp.text, f"{path}{query}")
                x_default = f"{origin}/" if path == "/" else f"{origin}{path}?lang=en"
                self.assertIn(f'hreflang="x-default" href="{x_default}"', resp.text, f"{path}{query}")

        english = self.client.get("/vacuum/").text
        dutch = self.client.get("/vacuum/?lang=nl").text
        self.assertIn('<h1 id="t-hero-h1">Fits exactly. Even that one odd hose.</h1>', english)
        self.assertIn('<h1 id="t-hero-h1">Past precies. Ook op die ene rare slang.</h1>', dutch)
        self.assertIn(f'<link rel="canonical" href="{origin}/?lang=nl">', dutch)
        for page in (english, dutch):
            self.assertNotRegex(page.split('<script type="application/json"')[0], r"\[\[|\|\|")

    def test_header_has_one_language_dropdown_that_stays_on_the_page(self) -> None:
        for path in ("/", "/adapters", "/meetgids", "/blog", "/contact", "/voorwaarden", "/retour-en-pasgarantie", "/privacy"):
            for lang, label in (("en", "Language: English"), ("nl", "Taal: Nederlands")):
                text = self.client.get(f"/vacuum{path}?lang={lang}").text
                self.assertEqual(text.count('id="lang-menu"'), 1, path)
                menu = text.split('id="lang-menu"')[1].split("</details>")[0]
                self.assertIn(f'<summary aria-label="{label}"', menu, path)
                self.assertRegex(menu, rf'data-lang="{lang}"[^>]* aria-current="true"')
                self.assertEqual(menu.count("aria-current"), 1, path)
                en_href = "/vacuum/" if path == "/" else f"/vacuum{path}?lang=en"
                self.assertIn(f'href="{en_href}" data-lang="en"', menu)
                self.assertIn(f'href="/vacuum{path}?lang=nl" data-lang="nl"', menu)
        for flag in ("gb", "nl"):
            resp = self.client.get(f"/vacuum/static/flags/{flag}.svg")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("image/svg+xml", resp.headers["content-type"])

    def test_checkout_page_checks_fields_with_the_server_rules(self) -> None:
        page = self.client.get("/vacuum/").text
        self.assertIn(f'"c-email": (v) => /{domain.EMAIL_RE.pattern}/.test(v)', page)
        for field in ("name", "email", "postcode", "house", "street", "city", "state"):
            self.assertRegex(page, rf'<input id="c-{field}" [^>]*aria-describedby="c-{field}-err"')
            self.assertIn(f'<p class="field-err" id="c-{field}-err"', page)

    def test_health_and_configurator_pages(self):
        h = self.client.get("/vacuum/health")
        self.assertEqual(h.status_code, 200)
        self.assertTrue(h.json()["db"])

        page = self.client.get("/vacuum/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Custom Vacuum Hose Adapter", page.text)
        self.assertIn("Compatibel onderdeel.", page.text)

        presets = self.client.get("/vacuum/api/presets")
        self.assertEqual(presets.status_code, 200)
        self.assertEqual(len(presets.json()["presets"]), 12)

    def test_order_without_stl_download_mollie_webhook_idempotency_and_paid_render(self):
        # Customer orders directly without ever hitting /api/stl (Brief Acceptance Check #4)
        payload = self._order_payload(bottom_diameter=32.4, angle=30.0)
        resp = self.client.post("/vacuum/api/orders", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        order_id = data["order_id"]
        pid = data["mollie_payment_id"]
        self.assertTrue(order_id.startswith("VAC-"))
        # 30° bend -> €21.95 + €6.95 NL shipping = €28.90 (2890 cents)
        self.assertEqual(data["total_cents"], 2890)
        self.assertEqual(self.mollie_create_calls[0]["method"], "ideal")
        self.assertEqual(self.mollie_create_calls[0]["amount"]["value"], "28.90")
        self.assertEqual(self.mollie_create_calls[0]["locale"], "nl_NL")
        self.assertNotIn("issuer", self.mollie_create_calls[0])

        # Unknown webhook ID must still return 200 OK
        unknown = self.client.post("/vacuum/api/webhooks/mollie", data={"id": "tr_does_not_exist"})
        self.assertEqual(unknown.status_code, 200)

        # Mark payment paid at Mollie and deliver webhook TWICE (idempotency check)
        self.mollie_payments[pid]["status"] = "paid"
        self.mollie_payments[pid]["paidAt"] = "2026-12-21T20:30:00+00:00"
        wh1 = self.client.post("/vacuum/api/webhooks/mollie", data={"id": pid})
        wh2 = self.client.post("/vacuum/api/webhooks/mollie", data={"id": pid})
        self.assertEqual(wh1.status_code, 200)
        self.assertEqual(wh2.status_code, 200)
        # Confirmation email + workshop alert sent exactly ONCE each (idempotent on wh2)
        self.assertEqual(len(self.mailer.sent_log), 2)
        confirm_mail = self.mailer.sent_log[0]
        self.assertIn(order_id, confirm_mail["subject"])
        self.assertIn("32,4 mm", confirm_mail["body"])
        self.assertIn("NL123456789B01", confirm_mail["body"])
        self.assertIn("html", confirm_mail)
        self.assertIn("#F1F0EB", confirm_mail["html"])
        self.assertIn("apple-touch-icon.png", confirm_mail["html"])
        self.assertIn("vacuumadapter.com</a>", confirm_mail["html"])
        self.assertIn("by Meloen Creations", confirm_mail["html"])
        self.assertIn("#FF6314", confirm_mail["html"])
        self.assertNotIn("#1D5FD6", confirm_mail["html"])
        self.assertIn(f"/orders/{order_id}?token=", confirm_mail["html"])
        self.assertIn("32 mm naar 35 mm verloop", confirm_mail["html"])
        self.assertIn("Geen", confirm_mail["html"])
        self.assertNotIn("h2d", confirm_mail["body"].lower())
        self.assertNotIn("bambu", confirm_mail["body"].lower())
        self.assertNotIn("h2d", confirm_mail["html"].lower())
        self.assertNotIn("bambu", confirm_mail["html"].lower())
        self.assertNotIn("1 werkdag", confirm_mail["html"].lower())
        self.assertNotIn("1 business day", confirm_mail["html"].lower())
        self.assertEqual(self.mailer.sent_log[1]["to"], "support@meloencreations.com")
        self.assertIn(order_id, self.mailer.sent_log[1]["subject"])

        # Run async Production File worker (Brief Acceptance Check #5)
        did_work = asyncio.run(self.app.state.worker.process_one_job())
        self.assertTrue(did_work)

        # Workshop opens Production File in /vacuum/admin
        unauth = self.client.get("/vacuum/admin")
        self.assertEqual(unauth.status_code, 401)

        headers = _basic_auth("workshop", "secret-bench-pw")
        dash = self.client.get("/vacuum/admin", headers=headers)
        self.assertEqual(dash.status_code, 200)
        self.assertIn(order_id, dash.text)
        self.assertIn("Customized", dash.text)

        stl_resp = self.client.get(f"/vacuum/admin/orders/{order_id}/files/{order_id}.stl", headers=headers)
        self.assertEqual(stl_resp.status_code, 200)
        self.assertEqual(stl_resp.content[80:], _fake_binary_stl(6)[80:])
        self.assertIn(f"ORD:{order_id}".encode("ascii"), stl_resp.content[:80])

        scad_resp = self.client.get(f"/vacuum/admin/orders/{order_id}/files/{order_id}.scad", headers=headers)
        self.assertEqual(scad_resp.status_code, 200)
        self.assertIn("diameter = 32.4;", scad_resp.text)

        # Packing slip includes both measured ends, KvK/BTW, and reprint rules
        slip = self.client.get(f"/vacuum/admin/orders/{order_id}/packing-slip", headers=headers)
        self.assertEqual(slip.status_code, 200)
        self.assertIn(order_id, slip.text)
        self.assertIn("32.4 mm", slip.text)
        self.assertIn("35.0 mm", slip.text)
        self.assertIn("Pasgarantie", slip.text)
        self.assertIn("Fit guarantee", slip.text)

        # Marking posted sends customer posted email with tracking
        post_resp = self.client.post(
            f"/vacuum/admin/orders/{order_id}/status",
            headers=headers,
            data={"status": "posted", "tracking_code": "3SPOSTNL12345"},
            follow_redirects=False,
        )
        self.assertEqual(post_resp.status_code, 303)
        self.assertEqual(len(self.mailer.sent_log), 3)
        posted_mail = self.mailer.sent_log[2]
        self.assertIn("3SPOSTNL12345", posted_mail["body"])
        self.assertIn("html", posted_mail)
        self.assertIn("3SPOSTNL12345", posted_mail["html"])
        self.assertIn("apple-touch-icon.png", posted_mail["html"])
        self.assertNotIn("h2d", posted_mail["html"].lower())
        self.assertNotIn("bambu", posted_mail["html"].lower())
        self.assertNotIn("1 werkdag", posted_mail["html"].lower())
        self.assertNotIn("1 business day", posted_mail["html"].lower())

    def test_redirect_before_webhook_fallback_recovers_paid_status(self):
        resp = self.client.post("/vacuum/api/orders", json=self._order_payload(lang="en"))
        data = resp.json()
        pid = data["mollie_payment_id"]
        self.mollie_payments[pid]["status"] = "paid"

        # Customer hits return page BEFORE webhook arrives
        ret = self.client.get(f"/vacuum/orders/{data['order_id']}?token={data['public_token']}")
        self.assertEqual(ret.status_code, 200)
        self.assertIn("Payment received", ret.text)
        self.assertIn('class="va-header"', ret.text)
        self.assertNotIn("Plus Jakarta", ret.text)
        self.assertIn("vacuum_checkout_v1", ret.text)
        self.assertEqual(len(self.mailer.sent_log), 2)
        self.assertIn("Order confirmed:", self.mailer.sent_log[0]["subject"])
        self.assertEqual(self.mailer.sent_log[1]["to"], "support@meloencreations.com")

        # Canceled payment links back with checkout=1 and leaves the details that the checkout saved
        # in the buyer's browser alone
        resp2 = self.client.post("/vacuum/api/orders", json=self._order_payload(lang="nl"))
        d2 = resp2.json()
        self.mollie_payments[d2["mollie_payment_id"]]["status"] = "canceled"
        ret2 = self.client.get(f"/vacuum/orders/{d2['order_id']}?token={d2['public_token']}")
        self.assertEqual(ret2.status_code, 200)
        self.assertIn("Betaling geannuleerd", ret2.text)
        self.assertIn("checkout=1", ret2.text)
        self.assertNotIn("vacuum_checkout_v1", ret2.text)
        self.assertIn("Werkplaatslaan", ret2.text)

        # Each unpaid status has its own wording, in the language of the order
        for status, headline in (("canceled", "Payment canceled"), ("expired", "Payment expired"), ("failed", "Payment failed")):
            d3 = self.client.post("/vacuum/api/orders", json=self._order_payload(lang="en")).json()
            self.mollie_payments[d3["mollie_payment_id"]]["status"] = status
            ret3 = self.client.get(f"/vacuum/orders/{d3['order_id']}?token={d3['public_token']}")
            self.assertIn(headline, ret3.text)

    def test_reprints_fit_error_free_and_customer_error_mollie(self):
        resp = self.client.post("/vacuum/api/orders", json=self._order_payload())
        parent_id = resp.json()["order_id"]
        headers = _basic_auth("workshop", "secret-bench-pw")

        # 1) €0 fit error -> bypasses Mollie, goes straight to paid + queued
        r_free = self.client.post(
            f"/vacuum/admin/orders/{parent_id}/reprint",
            headers=headers,
            data={"reprint_type": "reprint_fit_error", "new_bottom_diameter": ""},
        )
        self.assertEqual(r_free.status_code, 200)
        d_free = r_free.json()
        self.assertEqual(d_free["order_id"], f"{parent_id}-R1")
        self.assertEqual(d_free["status"], "paid")
        self.assertEqual(d_free["total_cents"], 0)
        self.assertIsNone(d_free["checkout_url"])

        # 2) €9.95 + €6.95 shipping -> creates Mollie iDEAL link
        r_paid = self.client.post(
            f"/vacuum/admin/orders/{parent_id}/reprint",
            headers=headers,
            data={"reprint_type": "reprint_measurement_error", "new_bottom_diameter": "33.2"},
        )
        self.assertEqual(r_paid.status_code, 200)
        d_paid = r_paid.json()
        self.assertEqual(d_paid["order_id"], f"{parent_id}-R2")
        self.assertEqual(d_paid["status"], "pending_payment")
        self.assertEqual(d_paid["total_cents"], 1690)
        self.assertIn("mollie.com/checkout", d_paid["checkout_url"])

    def test_worker_crash_recovery_retries_and_public_stl_cache_rate_limit(self):
        # Worker retries on transient failure and recovers stale 'rendering' jobs
        resp = self.client.post("/vacuum/api/orders", json=self._order_payload())
        oid = resp.json()["order_id"]
        pid = resp.json()["mollie_payment_id"]
        self.app.state.store.mark_paid_idempotent(pid)

        self.fail_next_renders = 1
        asyncio.run(self.app.state.worker.process_one_job())
        after_fail = self.app.state.store.get_order(oid)
        self.assertEqual(after_fail["render_status"], "queued")
        self.assertEqual(after_fail["render_attempts"], 1)

        # Simulate stale rendering job left behind by container crash
        with self.app.state.store._tx() as conn:
            conn.execute("UPDATE orders SET render_status = 'rendering' WHERE order_id = ?", (oid,))
        recovered = self.app.state.worker.recover_on_startup()
        self.assertEqual(recovered, 1)

        asyncio.run(self.app.state.worker.process_one_job())
        self.assertEqual(self.app.state.store.get_order(oid)["render_status"], "ready")

        # Public free STL caches identical geometry and rate-limits distinct renders
        c1 = domain.config_from_preset("tube-32-to-35").to_dict()
        r1 = self.client.post("/vacuum/api/stl", json=c1)
        r2 = self.client.post("/vacuum/api/stl", json=c1)  # cache hit
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(self.app.state.public_stl.render_calls, 1)

        c2 = {**c1, "bottom_diameter": 33.1}
        c3 = {**c1, "bottom_diameter": 34.1}
        self.assertEqual(self.client.post("/vacuum/api/stl", json=c2).status_code, 200)
        self.assertEqual(self.client.post("/vacuum/api/stl", json=c3).status_code, 429)

    def test_brief_section_9_acceptance_checks(self):
        # 1. Preset then edit: "32 to 35 mm" -> change diameter to 32.4 mm updates price/url
        ev1 = self.client.post(
            "/vacuum/api/evaluate",
            json={"configuration": {**domain.config_from_preset("tube-32-to-35").to_dict(), "bottom_diameter": 32.4}},
        ).json()
        self.assertTrue(ev1["valid"])
        self.assertTrue(ev1["customized"])
        self.assertEqual(ev1["pricing"]["first_unit_cents"], 1695)

        # 2. Price: straight €16.95 -> 30° bend €21.95
        ev2 = self.client.post(
            "/vacuum/api/evaluate",
            json={"configuration": {**domain.config_from_preset("tube-32-to-35").to_dict(), "angle": 30}},
        ).json()
        self.assertEqual(ev2["pricing"]["first_unit_cents"], 2195)

        # 3 & 7. V6 label does not say V7/V8/V10/V11/V15; unreleased connectors absent
        page_text = self.client.get("/vacuum/").text
        presets_text = json.dumps(self.client.get("/vacuum/api/presets").json())
        for forbidden in ("V7", "V8", "V10", "V11", "V15", "V12", "male plug", "H2D", "Bambu"):
            self.assertNotIn(forbidden, presets_text)
        self.assertNotIn("h2d", page_text.lower())
        self.assertNotIn("bambu", page_text.lower())
        # Note: Shark is permitted ONLY inside the legal trademark line, never as a preset!
        self.assertNotIn("shark", presets_text.lower())
        self.assertIn("Compatibel onderdeel.", page_text)
        self.assertIn("Compatible part.", page_text)

        # 6. Language: every preset name & fit rule exist in NL and EN
        for p in self.client.get("/vacuum/api/presets").json()["presets"]:
            self.assertTrue(p["label"]["nl"])
            self.assertTrue(p["label"]["en"])
        self.assertTrue(domain.LEGAL_COPY["nl"]["reprint"])
        self.assertTrue(domain.LEGAL_COPY["en"]["reprint"])

    def test_stripped_prefix_reverse_proxy_mode(self):
        # Simulates Caddy `handle_path /vacuum/*` stripping /vacuum before forwarding
        proxy_settings = Settings(
            base_path="",
            public_path_prefix="/vacuum",
            public_base_url="https://apps.meloencreations.com",
            data_dir=self.data_dir / "proxy",
            mollie_api_key="test_fakekey",
            admin_username="workshop",
            admin_password_hash=self.settings.admin_password_hash,
            start_background_worker=False,
        )
        proxy_app = create_app(proxy_settings, mollie_client=self.mollie, mailer=self.mailer)
        proxy_client = TestClient(proxy_app)
        self.assertEqual(proxy_client.get("/health").status_code, 200)
        self.assertEqual(proxy_client.get("/").status_code, 200)
        self.assertEqual(
            proxy_settings.webhook_url(),
            "https://apps.meloencreations.com/vacuum/api/webhooks/mollie",
        )
        admin = proxy_client.get("/admin", headers=_basic_auth("workshop", "secret-bench-pw"))
        self.assertEqual(admin.status_code, 200)
        self.assertIn('href="/vacuum/admin?status=paid"', admin.text)

    def test_public_stl_and_paid_order_stl_receive_distinct_watermarks(self):
        import generate

        cfg = domain.config_from_preset("festool-d27-to-32", lang="nl").to_dict()
        # Public free STL gets FREE watermark
        resp = self.client.post("/vacuum/api/stl", json={"configuration": cfg})
        self.assertEqual(resp.status_code, 200)
        free_wm = generate.read_stl_watermark(resp.content)
        self.assertTrue(free_wm["verified"])
        self.assertIn("FREE", free_wm["header"])

        # Paid workshop STL gets ORD:<order_id> watermark
        created = self.client.post(
            "/vacuum/api/orders",
            json={
                "configuration": cfg,
                "quantity": 1,
                "customer_name": "Jan Bakker",
                "customer_email": "jan@example.nl",
                "street": "Kerkstraat",
                "house_number": "12",
                "postal_code": "1234 AB",
                "city": "Utrecht",
            },
        ).json()
        oid = created["order_id"]
        pid = created["mollie_payment_id"]
        self.mollie_payments[pid]["status"] = "paid"
        self.client.post("/vacuum/api/webhooks/mollie", data={"id": pid})
        asyncio.run(self.app.state.worker.process_one_job())

        stl_resp = self.client.get(
            f"/vacuum/admin/orders/{oid}/files/{oid}.stl",
            headers=_basic_auth("workshop", "secret-bench-pw"),
        )
        self.assertEqual(stl_resp.status_code, 200)
        ord_wm = generate.read_stl_watermark(stl_resp.content)
        self.assertTrue(ord_wm["verified"])
        self.assertIn(f"ORD:{oid}", ord_wm["header"])

    def test_legal_trust_pages_and_seller_identity_present(self):
        root_html = self.client.get("/vacuum/").text
        self.assertNotIn("___SELLER_JSON___", root_html)
        self.assertNotIn("Meest gekozen", root_html)
        self.assertNotIn("1 werkdag", root_html.lower())
        self.assertNotIn("1 business day", root_html.lower())
        self.assertNotIn("2 werkdagen", root_html.lower())
        self.assertNotIn("2 working days", root_html.lower())
        self.assertIn("MeloenCreations", root_html)
        self.assertIn("12345678", root_html)  # test settings KvK injected dynamically
        self.assertIn("checkout-summary", root_html)
        self.assertIn("Stofzuigerkant, geprint", root_html)
        self.assertIn("Machinekant, geprint", root_html)
        self.assertIn('href="/vacuum/static/favicon.svg"', root_html)
        self.assertIn("GTM-PLHG9L2K", root_html)
        self.assertNotIn('<script async src="https://www.googletagmanager.com/gtm.js', root_html)
        for icon_path in ("/favicon.ico", "/apple-touch-icon.png", "/static/favicon.svg", "/static/favicon-32x32.png"):
            ir = self.client.get(f"/vacuum{icon_path}")
            self.assertEqual(ir.status_code, 200, f"{icon_path} failed")
            self.assertGreater(len(ir.content), 200)

        for path in ("/contact", "/voorwaarden", "/terms", "/retour-en-pasgarantie", "/returns", "/privacy"):
            for lang in ("nl", "en"):
                resp = self.client.get(f"/vacuum{path}?lang={lang}")
                self.assertEqual(resp.status_code, 200, f"{path}?lang={lang} failed")
                self.assertIn("MeloenCreations", resp.text)
                self.assertIn("support@meloencreations.com", resp.text)
                self.assertIn("12345678", resp.text)
                self.assertNotIn("1 werkdag", resp.text.lower())
                self.assertNotIn("1 business day", resp.text.lower())

    def test_worker_api_bearer_auth_sms_polling_and_remote_stl_rescue(self):
        import generate

        # Unauthenticated worker endpoints reject with 401
        self.assertEqual(self.client.get("/vacuum/api/worker/orders").status_code, 401)
        self.assertEqual(
            self.client.get("/vacuum/api/worker/orders", headers={"Authorization": "Bearer wrong"}).status_code,
            401,
        )

        # Create a paid order whose live VPS render fails all retries
        created = self.client.post("/vacuum/api/orders", json=self._order_payload()).json()
        oid = created["order_id"]
        pid = created["mollie_payment_id"]
        self.mollie_payments[pid]["status"] = "paid"
        self.client.post("/vacuum/api/webhooks/mollie", data={"id": pid})

        self.fail_next_renders = 3
        for _ in range(3):
            asyncio.run(self.app.state.worker.process_one_job())
        self.assertEqual(self.app.state.store.get_order(oid)["render_status"], "failed")

        worker_headers = {"Authorization": "Bearer test-worker-secret"}

        # 1) Worker lists paid orders for SMS notifications
        orders_resp = self.client.get("/vacuum/api/worker/orders", headers=worker_headers)
        self.assertEqual(orders_resp.status_code, 200)
        orders_list = orders_resp.json()["orders"]
        self.assertEqual(len(orders_list), 1)
        self.assertEqual(orders_list[0]["order_id"], oid)
        self.assertEqual(orders_list[0]["render_status"], "failed")

        # 2) Worker pulls the failed order as a remote STL render job
        job_resp = self.client.get("/vacuum/api/worker/render-jobs/next", headers=worker_headers)
        self.assertEqual(job_resp.status_code, 200)
        job = job_resp.json()["job"]
        self.assertIsNotNone(job)
        self.assertEqual(job["order_id"], oid)
        self.assertIn("diameter = 32;", job["scad_text"])

        # 3) Worker uploads the locally rendered binary STL back to the live shop
        raw_stl = _fake_binary_stl(120)
        up_resp = self.client.post(
            f"/vacuum/api/worker/render-jobs/{oid}/upload",
            headers={**worker_headers, "Content-Type": "model/stl"},
            content=raw_stl,
        )
        self.assertEqual(up_resp.status_code, 200)
        self.assertEqual(up_resp.json()["render_status"], "ready")
        self.assertEqual(up_resp.json()["triangles"], 120)

        # Order is now ready and carries the ORD:<order_id> watermark
        self.assertEqual(self.app.state.store.get_order(oid)["render_status"], "ready")
        stl_dl = self.client.get(
            f"/vacuum/admin/orders/{oid}/files/{oid}.stl",
            headers=_basic_auth("workshop", "secret-bench-pw"),
        )
        self.assertEqual(stl_dl.status_code, 200)
        wm = generate.read_stl_watermark(stl_dl.content)
        self.assertTrue(wm["verified"])
        self.assertIn(f"ORD:{oid}", wm["header"])

        # No more failed render jobs pending
        self.assertIsNone(
            self.client.get("/vacuum/api/worker/render-jobs/next", headers=worker_headers).json()["job"]
        )

    def test_multi_adapter_cart_pricing_rendering_emails_and_remote_rescue(self):
        import importlib.util
        import generate

        # 1) Cart evaluation: 5x straight (1695 + 4*1195 = 6475) + 1x 30° bend (2195) = 8670 (free NL shipping!)
        cfg_a = domain.config_from_preset("tube-32-to-35", lang="nl").to_dict()
        cfg_b = {**domain.config_from_preset("festool-d27-to-32", lang="nl").to_dict(), "angle": 30.0}
        ev_resp = self.client.post(
            "/vacuum/api/evaluate",
            json={
                "items": [
                    {"configuration": cfg_a, "quantity": 5},
                    {"configuration": cfg_b, "quantity": 1},
                ]
            },
        )
        self.assertEqual(ev_resp.status_code, 200)
        ev = ev_resp.json()
        self.assertTrue(ev["valid"])
        self.assertEqual(ev["item_count"], 2)
        self.assertEqual(ev["total_quantity"], 6)
        self.assertEqual(ev["pricing"]["subtotal_cents"], 8670)
        self.assertEqual(ev["pricing"]["shipping_cents"], 0)
        self.assertEqual(ev["pricing"]["total_cents"], 8670)

        # 2) Cart below free-shipping threshold: 1x straight + 1x straight = 3390 + 695 shipping = 4085
        small_eval = domain.evaluate_cart(
            [
                (domain.config_from_dict(cfg_a), 1),
                (domain.config_from_preset("festool-d27-to-32", lang="nl"), 1),
            ]
        )
        self.assertEqual(small_eval.subtotal_cents, 3390)
        self.assertEqual(small_eval.shipping_cents, 695)
        self.assertEqual(small_eval.total_cents, 4085)

        # 3) Place multi-adapter cart order via POST /api/orders
        order_resp = self.client.post(
            "/vacuum/api/orders",
            json={
                "items": [
                    {"configuration": cfg_a, "quantity": 5},
                    {"configuration": cfg_b, "quantity": 1},
                ],
                "customer_name": "Sanne Jansen",
                "customer_email": "sanne@example.nl",
                "street": "Houtlaan",
                "house_number": "8",
                "postal_code": "2511 AA",
                "city": "Den Haag",
            },
        )
        self.assertEqual(order_resp.status_code, 200)
        odata = order_resp.json()
        oid = odata["order_id"]
        pid = odata["mollie_payment_id"]
        self.assertEqual(odata["total_cents"], 8670)
        self.assertEqual(odata["item_count"], 2)
        self.assertEqual(odata["total_quantity"], 6)

        # 4) Mark paid via Mollie webhook -> confirmation email includes both adapters & Gratis shipping
        self.mollie_payments[pid]["status"] = "paid"
        self.client.post("/vacuum/api/webhooks/mollie", data={"id": pid})
        confirm = self.mailer.sent_log[0]
        self.assertIn("Adapter #1 (5×)", confirm["html"])
        self.assertIn("Adapter #2 (1×)", confirm["html"])
        self.assertIn("€86,70", confirm["html"])
        self.assertIn("Gratis", confirm["html"])
        self.assertIn("Adapter #1 (5x PETG", confirm["body"])
        self.assertIn("Adapter #2 (1x PETG", confirm["body"])

        # 5) Render both STLs via VPS worker and verify per-item artifacts & watermarks
        self.assertTrue(asyncio.run(self.app.state.worker.process_one_job()))
        headers = _basic_auth("workshop", "secret-bench-pw")
        for idx in (1, 2):
            stl_r = self.client.get(f"/vacuum/admin/orders/{oid}/files/{oid}-{idx}.stl", headers=headers)
            self.assertEqual(stl_r.status_code, 200)
            wm = generate.read_stl_watermark(stl_r.content)
            self.assertTrue(wm["verified"])
            self.assertIn(f"ORD:{oid}-{idx}", wm["header"])
            scad_r = self.client.get(f"/vacuum/admin/orders/{oid}/files/{oid}-{idx}.scad", headers=headers)
            self.assertEqual(scad_r.status_code, 200)

        # 6) Return page, Admin dashboard, and Packing Slip all show both adapters
        ret = self.client.get(f"/vacuum/orders/{oid}?token={odata['public_token']}")
        self.assertEqual(ret.status_code, 200)
        self.assertIn("Adapter #1 · 5× PETG", ret.text)
        self.assertIn("Adapter #2 · 1× PETG", ret.text)
        self.assertIn("vacuum_cart_v1", ret.text)

        admin_html = self.client.get("/vacuum/admin", headers=headers).text
        self.assertIn(f"{oid}-1.stl", admin_html)
        self.assertIn(f"{oid}-2.stl", admin_html)
        self.assertIn("STL #1", admin_html)
        self.assertIn("STL #2", admin_html)

        slip_html = self.client.get(f"/vacuum/admin/orders/{oid}/packing-slip", headers=headers).text
        self.assertIn("Adapter #1", slip_html)
        self.assertIn("Adapter #2", slip_html)
        self.assertIn("5× PETG", slip_html)
        self.assertIn("6× PETG", slip_html)

        # 7) Worker API & Home Worker multi-item SMS + sequential item STL rescue
        worker_headers = {"Authorization": "Bearer test-worker-secret"}
        w_orders = self.client.get("/vacuum/api/worker/orders", headers=worker_headers).json()["orders"]
        self.assertEqual(w_orders[0]["item_count"], 2)
        self.assertEqual(len(w_orders[0]["items"]), 2)

        import types
        if "paho" not in sys.modules:
            paho_mod = types.ModuleType("paho")
            mqtt_mod = types.ModuleType("paho.mqtt")
            client_mod = types.ModuleType("paho.mqtt.client")
            client_mod.Client = object
            client_mod.MQTTMessage = object
            sys.modules["paho"] = paho_mod
            sys.modules["paho.mqtt"] = mqtt_mod
            sys.modules["paho.mqtt.client"] = client_mod
        hw_spec = importlib.util.spec_from_file_location("home_worker_mod", ROOT / "home-worker" / "worker.py")
        hw_mod = importlib.util.module_from_spec(hw_spec)
        sys.modules["home_worker_mod"] = hw_mod
        hw_spec.loader.exec_module(hw_mod)
        sms_text = hw_mod.format_order_sms(w_orders[0], "https://vacuumadapter.com")
        self.assertIn("6x PETG (2 ontwerpen):", sms_text)
        self.assertIn("1) 5x", sms_text)
        self.assertIn("2) 1x", sms_text)

        # Requeue & fail render so home-worker rescues item 1 then item 2
        self.app.state.store.requeue_render(oid)
        self.fail_next_renders = 3
        for _ in range(3):
            asyncio.run(self.app.state.worker.process_one_job())
        self.assertEqual(self.app.state.store.get_order(oid)["render_status"], "failed")

        job1 = self.client.get("/vacuum/api/worker/render-jobs/next", headers=worker_headers).json()["job"]
        self.assertEqual(job1["item_index"], 1)
        self.assertEqual(job1["artifact_stem"], f"{oid}-1")
        up1 = self.client.post(
            f"/vacuum/api/worker/render-jobs/{oid}/upload?item_index=1",
            headers={**worker_headers, "Content-Type": "model/stl"},
            content=_fake_binary_stl(50),
        )
        self.assertEqual(up1.status_code, 200)
        self.assertEqual(up1.json()["render_status"], "queued")  # item 2 still pending

        job2 = self.client.get("/vacuum/api/worker/render-jobs/next", headers=worker_headers).json()["job"]
        self.assertEqual(job2["item_index"], 2)
        self.assertEqual(job2["artifact_stem"], f"{oid}-2")
        up2 = self.client.post(
            f"/vacuum/api/worker/render-jobs/{oid}/upload?item_index=2",
            headers={**worker_headers, "Content-Type": "model/stl"},
            content=_fake_binary_stl(75),
        )
        self.assertEqual(up2.status_code, 200)
        self.assertEqual(up2.json()["render_status"], "ready")
        self.assertEqual(self.app.state.store.get_order(oid)["render_status"], "ready")

    def test_nl_address_lookup_via_pdok_bag_and_cache(self):
        # Valid postcode + house number returns official street & city and caches repeat requests
        r1 = self.client.get("/vacuum/api/nl-address", params={"postcode": "2571ag", "house_number": "495a"})
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertTrue(d1["found"])
        self.assertEqual(d1["postcode"], "2571 AG")
        self.assertEqual(d1["street"], "Loosduinseweg")
        self.assertEqual(d1["city"], "'s-Gravenhage")
        self.assertEqual(len(self.pdok_calls), 1)

        # Second identical lookup hits cache without calling PDOK again
        r2 = self.client.get("/vacuum/api/nl-address", params={"postcode": "2571 AG", "house_number": "495A"})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["street"], "Loosduinseweg")
        self.assertEqual(len(self.pdok_calls), 1)

        # Unknown address returns found=False cleanly
        r3 = self.client.get("/vacuum/api/nl-address", params={"postcode": "2571AG", "house_number": "99999"})
        self.assertEqual(r3.status_code, 200)
        self.assertFalse(r3.json()["found"])

        # Invalid postcode short-circuits without hitting upstream
        calls_before = len(self.pdok_calls)
        r4 = self.client.get("/vacuum/api/nl-address", params={"postcode": "0000 AA", "house_number": "1"})
        self.assertEqual(r4.status_code, 200)
        self.assertFalse(r4.json()["found"])
        self.assertEqual(len(self.pdok_calls), calls_before)

    def test_market_activity_tracking_grouping_filtering_csv_and_mobile_admin(self):
        admin_headers = _basic_auth("workshop", "secret-bench-pw")
        mobile_headers = {
            "X-Forwarded-For": "82.161.42.99, 172.18.0.1",
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Mobile/15E148",
        }
        desktop_headers = {
            "X-Forwarded-For": "145.53.10.22",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/131.0",
        }

        # 1) Mobile visitor tries a custom Festool D27 -> 38 mm angled adapter (deduped on repeat)
        cfg_try = {
            **domain.config_from_preset("festool-d27-to-32", lang="nl").to_dict(),
            "bottom_diameter": 38.0,
            "angle": 30.0,
        }
        t1 = self.client.post(
            "/vacuum/api/telemetry",
            headers=mobile_headers,
            json={"event_type": "creator_try", "configuration": cfg_try, "visitor_id": "v_mob1", "session_id": "s_mob1"},
        )
        t2 = self.client.post(
            "/vacuum/api/telemetry",
            headers=mobile_headers,
            json={"event_type": "creator_try", "configuration": cfg_try, "visitor_id": "v_mob1", "session_id": "s_mob1"},
        )
        self.assertEqual(t1.status_code, 200)
        self.assertEqual(t2.status_code, 200)

        # Spoofed event_type is rejected silently
        spoof = self.client.post(
            "/vacuum/api/telemetry",
            headers=mobile_headers,
            json={"event_type": "order_paid", "configuration": cfg_try},
        )
        self.assertFalse(spoof.json()["ok"])

        # Same mobile visitor adds to cart
        c_add = self.client.post(
            "/vacuum/api/telemetry",
            headers=mobile_headers,
            json={"event_type": "cart_add", "configuration": cfg_try, "quantity": 2, "visitor_id": "v_mob1", "session_id": "s_mob1"},
        )
        self.assertTrue(c_add.json()["ok"])

        # Desktop visitor downloads a free STL of a Dyson V6 adapter
        cfg_dyson = {**domain.config_from_preset("dyson-v6-to-32", lang="en").to_dict(), "bottom_diameter": 34.5}
        stl_dl = self.client.post(
            "/vacuum/api/stl",
            headers=desktop_headers,
            json={"configuration": cfg_dyson, "visitor_id": "v_desk1", "session_id": "s_desk1"},
        )
        self.assertEqual(stl_dl.status_code, 200)

        # Mobile visitor places an order -> links identity (name/email) to their earlier IP/visitor events
        ord_resp = self.client.post(
            "/vacuum/api/orders",
            headers=mobile_headers,
            json={
                "configuration": cfg_try,
                "quantity": 2,
                "customer_name": "Klaas Bakker",
                "customer_email": "klaas@example.nl",
                "street": "Kanaalweg",
                "house_number": "12",
                "postal_code": "2628 EB",
                "city": "Delft",
                "visitor_id": "v_mob1",
                "session_id": "s_mob1",
            },
        )
        self.assertEqual(ord_resp.status_code, 200)
        oid = ord_resp.json()["order_id"]

        # Verify activity query counts (creator_try deduped to 1, cart_add=1, stl_download=1, order_created=1)
        summary = self.app.state.store.query_activity(days=30, group_by="spec")
        self.assertEqual(summary["kpis"]["creator_try"], 1)
        self.assertEqual(summary["kpis"]["cart_add"], 1)
        self.assertEqual(summary["kpis"]["stl_download"], 1)
        self.assertEqual(summary["kpis"]["order_created"], 1)
        self.assertEqual(summary["kpis"]["unique_ips"], 2)

        # Mobile admin orders view requires auth, supports search, and shows client IP chip
        self.assertEqual(self.client.get("/vacuum/admin/activity").status_code, 401)
        dash = self.client.get("/vacuum/admin", params={"q": "Klaas"}, headers=admin_headers)
        self.assertEqual(dash.status_code, 200)
        self.assertIn("order-card", dash.text)
        self.assertIn(oid, dash.text)
        self.assertIn("82.161.42.99", dash.text)

        # Every group_by mode & filter renders cleanly
        for grp in ("spec", "diameter", "preset", "visitor", "day", "none"):
            act = self.client.get("/vacuum/admin/activity", params={"group_by": grp, "days": 30}, headers=admin_headers)
            self.assertEqual(act.status_code, 200, f"group_by={grp} failed")
            self.assertIn("Market &amp; Activity", act.text)
        filtered = self.client.get(
            "/vacuum/admin/activity",
            params={"group_by": "none", "feature": "angled", "device": "mobile", "q": "82.161.42.99"},
            headers=admin_headers,
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertIn("CLEANTEC D27 → Ø38.0 in (30°)", filtered.text)
        self.assertIn("Klaas Bakker", filtered.text)
        self.assertNotIn("145.53.10.22", filtered.text)

        # CSV export includes matching events
        csv_resp = self.client.get("/vacuum/admin/activity.csv", params={"days": 30}, headers=admin_headers)
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp.headers["content-type"])
        self.assertIn("82.161.42.99", csv_resp.text)
        self.assertIn("145.53.10.22", csv_resp.text)
        self.assertIn("stl_download", csv_resp.text)

    def test_admin_five_hour_ip_lockout_anti_spoof_and_login_history(self):
        attacker_ip = "82.161.42.55"
        admin_ip = "145.53.10.10"
        bad_auth = _basic_auth("hacker", "wrong-secret-pw")
        good_auth = _basic_auth("workshop", "secret-bench-pw")

        # 1) Unauthenticated browser prompt (no Authorization header) must NOT count as a failure
        for _ in range(5):
            r_prompt = self.client.get("/vacuum/admin", headers={"X-Forwarded-For": attacker_ip})
            self.assertEqual(r_prompt.status_code, 401)

        # 2) First 3 wrong credential attempts return 401
        for attempt in range(3):
            r = self.client.get("/vacuum/admin", headers={**bad_auth, "X-Forwarded-For": attacker_ip})
            self.assertEqual(r.status_code, 401, f"Attempt {attempt + 1} should still be 401")

        # 3) 4th wrong attempt (> 3) triggers 5-hour IP block (429 Too Many Requests)
        r4 = self.client.get("/vacuum/admin", headers={**bad_auth, "X-Forwarded-For": attacker_ip})
        self.assertEqual(r4.status_code, 429)
        self.assertGreaterEqual(int(r4.headers.get("Retry-After", "0")), 17900)

        # 4) Blocked IP cannot log in even with VALID credentials, nor by spoofing leftmost X-Forwarded-For
        r_valid_while_blocked = self.client.get("/vacuum/admin", headers={**good_auth, "X-Forwarded-For": attacker_ip})
        self.assertEqual(r_valid_while_blocked.status_code, 429)
        r_spoof = self.client.get(
            "/vacuum/admin",
            headers={**good_auth, "X-Forwarded-For": f"1.2.3.4, {attacker_ip}"},
        )
        self.assertEqual(r_spoof.status_code, 429)

        # 5) Different legitimate IP logs in cleanly, sees active lockout & login history (no passwords stored)
        sec = self.client.get("/vacuum/admin/security", headers={**good_auth, "X-Forwarded-For": admin_ip})
        self.assertEqual(sec.status_code, 200)
        self.assertIn("Active 5-Hour IP Lockouts (1)", sec.text)
        self.assertIn(attacker_ip, sec.text)
        self.assertIn(admin_ip, sec.text)
        self.assertIn("hacker", sec.text)
        self.assertNotIn("wrong-secret-pw", sec.text)
        self.assertNotIn("secret-bench-pw", sec.text)

        # 6) Admin unblocks the IP -> attacker IP can now authenticate with valid credentials
        unblock = self.client.post(
            "/vacuum/admin/security/unblock",
            headers={**good_auth, "X-Forwarded-For": admin_ip},
            data={"ip_address": attacker_ip},
            follow_redirects=False,
        )
        self.assertEqual(unblock.status_code, 303)
        r_after = self.client.get("/vacuum/admin", headers={**good_auth, "X-Forwarded-For": attacker_ip})
        self.assertEqual(r_after.status_code, 200)

    def test_blog_cta_buttons_open_existing_presets(self):
        from shop import blog_data

        preset_ids = {p["id"] for p in self.client.get("/vacuum/api/presets").json()["presets"]}
        for post in blog_data.list_posts():
            self.assertIn(post["cta_preset"], preset_ids, f"Broken CTA preset in {post['slug']}")
            for lang in ("nl", "en"):
                art = self.client.get(f"/vacuum/blog/{post['slug']}?lang={lang}")
                self.assertIn(f"/vacuum/?preset={post['cta_preset']}&amp;lang={lang}", art.text)

    def test_multilingual_blog_seo_images_sitemap_and_non_ai_copy(self):
        from shop import blog_data

        posts = blog_data.list_posts()
        self.assertGreaterEqual(len(posts), 4)

        # Verify blog index & every post in NL and EN with SEO metadata and generated images
        for lang in ("nl", "en"):
            idx = self.client.get(f"/vacuum/blog?lang={lang}")
            self.assertEqual(idx.status_code, 200)
            self.assertIn('rel="alternate" hreflang="nl"', idx.text)
            self.assertIn('rel="alternate" hreflang="en"', idx.text)
            self.assertIn('application/ld+json', idx.text)

        banned_ai_words = (
            "delve", "tapestry", "pivotal", "underscore", "foster", "game-changer",
            "seamless", "vibrant", "embark", "cutting-edge", "elevate", "testament",
            "realm", "revolutionize", "in conclusion", "it is worth noting",
            "duiken in", "baanbrekend", "naadloos", "al met al",
        )
        for p in posts:
            img_r = self.client.get(f"/vacuum{p['image']}")
            self.assertEqual(img_r.status_code, 200, f"Missing blog image {p['image']}")
            self.assertGreater(len(img_r.content), 100_000)
            for lang in ("nl", "en"):
                art = self.client.get(f"/vacuum/blog/{p['slug']}?lang={lang}")
                self.assertEqual(art.status_code, 200)
                self.assertIn(p[lang]["title"], art.text)
                self.assertIn("BlogPosting", art.text)
                self.assertIn('rel="canonical"', art.text)
                lower_body = (p[lang]["title"] + " " + p[lang]["excerpt"] + " " + p[lang]["body_html"]).lower()
                for bad in banned_ai_words:
                    self.assertNotIn(bad, lower_body, f"AI cliché '{bad}' found in {p['slug']} ({lang})")

        self.assertEqual(self.client.get("/vacuum/blog/does-not-exist").status_code, 404)

        robots = self.client.get("/vacuum/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Sitemap:", robots.text)
        self.assertIn("Disallow: /admin", robots.text)

        sitemap = self.client.get("/vacuum/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertIn("application/xml", sitemap.headers["content-type"])
        for p in posts:
            self.assertIn(f"/blog/{p['slug']}?lang=nl", sitemap.text)
            self.assertIn(f"/blog/{p['slug']}?lang=en", sitemap.text)

    def test_googlebot_full_site_seo_scraper_audit(self):
        import re
        import xml.etree.ElementTree as ET

        # 1) Robots.txt disallows private areas & points to sitemap
        robots = self.client.get("/vacuum/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn("Disallow: /admin", robots.text)
        self.assertIn("Disallow: /orders/", robots.text)
        self.assertIn("Disallow: /api/", robots.text)
        self.assertIn("Sitemap:", robots.text)

        # 2) Parse sitemap.xml strictly and crawl EVERY listed URL with GET + HEAD
        sm_resp = self.client.get("/vacuum/sitemap.xml")
        self.assertEqual(sm_resp.status_code, 200)
        root = ET.fromstring(sm_resp.text)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text for el in root.findall("sm:url/sm:loc", ns) if el.text]
        self.assertGreaterEqual(len(locs), 20)

        origin = self.settings.public_base_url.rstrip("/")
        for loc in locs:
            rel = loc[len(origin):] if loc.startswith(origin) else loc
            head_r = self.client.head(rel)
            self.assertEqual(head_r.status_code, 200, f"HEAD {rel} failed with {head_r.status_code}")
            resp = self.client.get(rel)
            self.assertEqual(resp.status_code, 200, f"GET {rel} failed")
            text = resp.text

            # Core meta tags & viewport
            self.assertIn('<meta name="viewport"', text, f"{rel} missing viewport")
            m_title = re.search(r"<title>(.*?)</title>", text, re.S)
            self.assertIsNotNone(m_title, f"{rel} missing <title>")
            self.assertGreater(len(m_title.group(1).strip()), 15, f"{rel} title too short")
            m_desc = re.search(r'<meta name="description" content="([^"]+)"', text)
            self.assertIsNotNone(m_desc, f"{rel} missing meta description")
            self.assertGreater(len(m_desc.group(1).strip()), 40, f"{rel} meta description too short")

            # Self-referencing canonical + hreflang + x-default + OG
            self.assertIn(f'<link rel="canonical" href="{loc}">', text, f"{rel} canonical mismatch")
            self.assertIn('rel="alternate" hreflang="nl"', text, f"{rel} missing hreflang=nl")
            self.assertIn('rel="alternate" hreflang="en"', text, f"{rel} missing hreflang=en")
            self.assertIn('rel="alternate" hreflang="x-default"', text, f"{rel} missing x-default")
            self.assertIn('property="og:image"', text, f"{rel} missing og:image")
            self.assertIn('name="twitter:card"', text, f"{rel} missing twitter:card")

            # Valid JSON-LD structured data on every indexable page
            ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
            self.assertGreaterEqual(len(ld_blocks), 1, f"{rel} missing JSON-LD")
            for block in ld_blocks:
                parsed = json.loads(block)
                self.assertEqual(parsed.get("@context"), "https://schema.org")

            # Single non-empty H1 and zero empty H2 tags in raw SSR HTML
            h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", text, re.S)
            self.assertEqual(len(h1s), 1, f"{rel} should have exactly 1 <h1>, found {len(h1s)}")
            self.assertTrue(h1s[0].strip(), f"{rel} has empty <h1>")
            for h2_inner in re.findall(r"<h2[^>]*>(.*?)</h2>", text, re.S):
                self.assertTrue(re.sub(r"<[^>]+>", "", h2_inner).strip(), f"{rel} has empty <h2>")

        # 3) Parameterized configurator URL & legal aliases canonicalize cleanly (no duplicate content)
        param_home = self.client.get("/vacuum/?preset=festool-d27-to-32&bd=32.4")
        self.assertIn(f'<link rel="canonical" href="{origin}/vacuum/">', param_home.text)
        terms_alias = self.client.get("/vacuum/terms?lang=en")
        self.assertIn(f'<link rel="canonical" href="{origin}/vacuum/voorwaarden?lang=en">', terms_alias.text)
        returns_alias = self.client.get("/vacuum/returns?lang=en")
        self.assertIn(f'<link rel="canonical" href="{origin}/vacuum/retour-en-pasgarantie?lang=en">', returns_alias.text)

        # 4) Private pages emit noindex meta + X-Robots-Tag header
        admin_r = self.client.get("/vacuum/admin", headers=_basic_auth("workshop", "secret-bench-pw"))
        self.assertEqual(admin_r.headers.get("x-robots-tag"), "noindex, nofollow")
        self.assertIn('content="noindex, nofollow, noarchive"', admin_r.text)

        # 5) Static icons/images support HEAD + Cache-Control
        for asset in ("/vacuum/apple-touch-icon.png", "/vacuum/favicon.ico", "/vacuum/static/blog/vacuum-hose-sizes.jpg"):
            hr = self.client.head(asset)
            self.assertEqual(hr.status_code, 200, f"HEAD {asset} failed")
            self.assertIn("max-age=", hr.headers.get("cache-control", ""))

    def test_contact_form_and_anti_spam_protections(self):
        import re
        import time

        # 1) Bilingual /contact pages render form, topics, hidden honeypot & signed form_token
        for lang, expected_heading in (
            ("nl", "Stuur ons een bericht"),
            ("en", "Send us a message"),
        ):
            page = self.client.get(f"/vacuum/contact?lang={lang}")
            self.assertEqual(page.status_code, 200)
            self.assertIn('id="contact-form"', page.text)
            self.assertIn(expected_heading, page.text)
            self.assertIn('value="model_request"', page.text)
            self.assertIn('value="shipping_country"', page.text)
            self.assertIn('value="payment_question"', page.text)
            self.assertIn('name="website"', page.text)
            m_tok = re.search(r'name="form_token" value="([^"]+)"', page.text)
            self.assertIsNotNone(m_tok)

        fresh_page = self.client.get("/vacuum/contact?lang=nl")
        fresh_token = re.search(r'name="form_token" value="([^"]+)"', fresh_page.text).group(1)
        valid_token = self.settings.make_contact_token(issued_at=int(time.time()) - 12)
        expired_token = self.settings.make_contact_token(issued_at=int(time.time()) - 90_000)

        # 2) Honeypot trap: shadow-drops silently (200) without sending email
        r_hp = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.10"},
            json={
                "topic": "other",
                "name": "Spam Bot",
                "email": "bot@spam.example",
                "message": "Hello I am definitely a real human asking a question.",
                "website": "https://spam-offer.example",
                "form_token": valid_token,
                "language": "en",
            },
        )
        self.assertEqual(r_hp.status_code, 200)
        self.assertEqual(len(self.mailer.sent_log), 0)

        # 3) Timing guard (< 3s): rejects instant bot submission with 400 & no email
        r_fast = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.11"},
            json={
                "topic": "model_request",
                "name": "Fast Bot",
                "email": "fast@example.com",
                "message": "Submitting in zero milliseconds after page load.",
                "website": "",
                "form_token": fresh_token,
                "language": "nl",
            },
        )
        self.assertEqual(r_fast.status_code, 400)
        self.assertEqual(len(self.mailer.sent_log), 0)

        # 4) Forged & expired tokens rejected with 400
        for bad_tok in ("12345.forgedsig", expired_token, ""):
            r_tok = self.client.post(
                "/vacuum/api/contact",
                headers={"X-Forwarded-For": "82.161.42.12"},
                json={
                    "topic": "other",
                    "name": "Bad Token",
                    "email": "bad@example.com",
                    "message": "Trying to bypass the contact form token check.",
                    "website": "",
                    "form_token": bad_tok,
                    "language": "en",
                },
            )
            self.assertEqual(r_tok.status_code, 400)
        self.assertEqual(len(self.mailer.sent_log), 0)

        # 5) Content / URL spam filter: shadow-drops silently without sending email
        r_spam = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.13"},
            json={
                "topic": "other",
                "name": "SEO Marketer",
                "email": "seo@agency.example",
                "message": "Boost your site today, buy backlinks at https://a.test https://b.test https://c.test",
                "website": "",
                "form_token": valid_token,
                "language": "en",
            },
        )
        self.assertEqual(r_spam.status_code, 200)
        self.assertEqual(len(self.mailer.sent_log), 0)

        # 6) Validation rejects invalid email / too-short message with 422
        r_val = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.14"},
            json={
                "topic": "payment_question",
                "name": "A",
                "email": "not-an-email",
                "message": "short",
                "website": "",
                "form_token": valid_token,
                "language": "nl",
            },
        )
        self.assertEqual(r_val.status_code, 422)
        self.assertEqual(len(self.mailer.sent_log), 0)

        # 7) Legitimate inquiry: stored, emailed to support AND confirmation to consumer, visible in /admin/messages
        r_ok = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.20"},
            json={
                "topic": "shipping_country",
                "name": "Sophie Peeters",
                "email": "sophie@example.be",
                "country": "België",
                "model_or_order": "Dyson V15 Detect + Bosch GAS 18V",
                "message": "Hallo, verzenden jullie ook een op maat gemaakte adapter naar Antwerpen en kan ik met Bancontact betalen?",
                "website": "",
                "form_token": valid_token,
                "language": "nl",
            },
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertTrue(r_ok.json().get("ok"))
        self.assertEqual(len(self.mailer.sent_log), 2)
        sent_support = self.mailer.sent_log[0]
        self.assertEqual(sent_support["to"], "support@meloencreations.com")
        self.assertEqual(sent_support["reply_to"], "sophie@example.be")
        self.assertIn("Sophie Peeters", sent_support["body"])
        self.assertIn("België", sent_support["body"])
        self.assertIn("Dyson V15 Detect", sent_support["body"])
        self.assertIn("Bancontact", sent_support["body"])
        self.assertIn("vacuumadapter.com", sent_support.get("html", ""))

        sent_customer = self.mailer.sent_log[1]
        self.assertEqual(sent_customer["to"], "sophie@example.be")
        self.assertEqual(sent_customer["reply_to"], "support@meloencreations.com")
        self.assertIn("We hebben uw bericht ontvangen", sent_customer["subject"])
        self.assertIn("Sophie Peeters", sent_customer["body"])
        self.assertIn("Dyson V15 Detect", sent_customer["body"])
        self.assertIn("Bancontact", sent_customer["body"])
        self.assertIn("vacuumadapter.com", sent_customer.get("html", ""))
        self.assertNotIn("1 werkdag", sent_customer["body"].lower())
        self.assertNotIn("1 werkdag", sent_customer.get("html", "").lower())

        # Also verify English consumer confirmation email
        r_en = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.21"},
            json={
                "topic": "model_request",
                "name": "Mark Taylor",
                "email": "mark@example.co.uk",
                "country": "United Kingdom",
                "model_or_order": "Henry Numatic 32mm",
                "message": "Do you ship custom 32mm adapters to the UK and accept card payments?",
                "website": "",
                "form_token": valid_token,
                "language": "en",
            },
        )
        self.assertEqual(r_en.status_code, 200)
        self.assertEqual(len(self.mailer.sent_log), 4)
        en_customer = self.mailer.sent_log[3]
        self.assertEqual(en_customer["to"], "mark@example.co.uk")
        self.assertIn("We received your message", en_customer["subject"])
        self.assertIn("Henry Numatic 32mm", en_customer["body"])

        # 8) Duplicate submission guard (24h) returns 429 & sends no extra email
        r_dup = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.20"},
            json={
                "topic": "shipping_country",
                "name": "Sophie Peeters",
                "email": "sophie@example.be",
                "country": "België",
                "model_or_order": "Dyson V15 Detect + Bosch GAS 18V",
                "message": "Hallo, verzenden jullie ook een op maat gemaakte adapter naar Antwerpen en kan ik met Bancontact betalen?",
                "website": "",
                "form_token": valid_token,
                "language": "nl",
            },
        )
        self.assertEqual(r_dup.status_code, 429)
        self.assertEqual(len(self.mailer.sent_log), 4)

        # 9) IP Rate Limit: max 3 submissions per hour per IP
        for i in range(3):
            rr = self.client.post(
                "/vacuum/api/contact",
                headers={"X-Forwarded-For": "82.161.42.99"},
                json={
                    "topic": "model_request",
                    "name": f"Klant {i}",
                    "email": f"klant{i}@example.nl",
                    "message": f"Vraag nummer {i} over een specifieke Makita stofzuiger aansluiting.",
                    "website": "",
                    "form_token": valid_token,
                    "language": "nl",
                },
            )
            self.assertEqual(rr.status_code, 200)
        r_rl = self.client.post(
            "/vacuum/api/contact",
            headers={"X-Forwarded-For": "82.161.42.99"},
            json={
                "topic": "model_request",
                "name": "Klant 4",
                "email": "klant4@example.nl",
                "message": "Vierde bericht binnen een uur vanaf hetzelfde IP-adres.",
                "website": "",
                "form_token": valid_token,
                "language": "nl",
            },
        )
        self.assertEqual(r_rl.status_code, 429)

        # 10) /admin/messages requires auth, displays legit inbox & spam log, supports status updates
        self.assertEqual(self.client.get("/vacuum/admin/messages").status_code, 401)
        auth = _basic_auth("workshop", "secret-bench-pw")
        inbox = self.client.get("/vacuum/admin/messages", headers=auth)
        self.assertEqual(inbox.status_code, 200)
        self.assertEqual(inbox.headers.get("x-robots-tag"), "noindex, nofollow")
        self.assertIn("Sophie Peeters", inbox.text)
        self.assertIn("sophie@example.be", inbox.text)
        self.assertIn("Dyson V15 Detect", inbox.text)
        self.assertNotIn("SEO Marketer", inbox.text)

        spam_tab = self.client.get("/vacuum/admin/messages?status=spam", headers=auth)
        self.assertEqual(spam_tab.status_code, 200)
        self.assertIn("honeypot", spam_tab.text)
        self.assertIn("too_fast", spam_tab.text)
        self.assertIn("spam_content", spam_tab.text)

        m_id = re.search(r'/vacuum/admin/messages/(\d+)/status', inbox.text)
        self.assertIsNotNone(m_id)
        msg_id = m_id.group(1)
        upd = self.client.post(
            f"/vacuum/admin/messages/{msg_id}/status",
            headers=auth,
            data={"status": "replied"},
            follow_redirects=False,
        )
        self.assertEqual(upd.status_code, 303)
        replied_tab = self.client.get("/vacuum/admin/messages?status=replied", headers=auth)
        self.assertEqual(replied_tab.status_code, 200)
        self.assertIn("replied", replied_tab.text)

    # ------------------------------------------------------------------
    # Discount codes
    # ------------------------------------------------------------------
    def _discount(self, code: str, kind: str, value: int = 0, **kw) -> dict:
        return self.app.state.store.create_discount_code(code=code, kind=kind, value=value, **kw)

    def _order(self, code: str | None = None, quantity: int = 1) -> httpx.Response:
        payload = {**self._order_payload(), "quantity": quantity, "discount_code": code}
        return self.client.post("/vacuum/api/orders", json=payload)

    def _pay(self, order: dict, status: str = "paid") -> None:
        pid = order["mollie_payment_id"]
        self.mollie_payments[pid]["status"] = status
        self.client.post("/vacuum/api/webhooks/mollie", data={"id": pid})

    def test_discount_kinds_change_the_charged_total_and_show_on_every_document(self):
        self._discount("WELKOM5", "amount", 500)
        self._discount("TIENVANAF50", "amount", 1000, min_subtotal_cents=5000)
        self._discount("TIENPROCENT", "percent", 10)
        self._discount("GRATISPOST", "shipping")

        # 1 adapter: 16.95 + 6.95; 4 adapters: 16.95 + 3 x 11.95 = 52.80 with free shipping
        for code, quantity, total in (
            (" welkom5 ", 1, 1890),
            ("TIENVANAF50", 4, 4280),
            ("TIENPROCENT", 1, 2220),  # 10% of 16.95 rounds to 1.70
            ("GRATISPOST", 1, 1695),
        ):
            resp = self._order(code, quantity)
            self.assertEqual(resp.status_code, 200, resp.text)
            self.assertEqual(resp.json()["total_cents"], total)
            self.assertEqual(self.mollie_create_calls[-1]["amount"]["value"], f"{total / 100:.2f}")

        for code, quantity, text in (("TIENVANAF50", 3, "minimaal €50,00 aan adapters. Verzendkosten tellen niet mee"), ("GRATISPOST", 4, "al gratis"), ("NOPE", 1, "niet geldig")):
            resp = self._order(code, quantity)
            self.assertEqual(resp.status_code, 422)
            self.assertIn(text, resp.json()["detail"][0])
        self.assertEqual(len(self.mollie_create_calls), 4)

        order = self._order("WELKOM5").json()
        self._pay(order)
        oid = order["order_id"]
        stored = self.app.state.store.get_order(oid)
        self.assertEqual(stored["vat_cents"], domain.extract_vat_cents(1890))
        mail, alert = self.mailer.sent_log[-2:]
        for text in (mail["body"], mail["html"], alert["body"]):
            self.assertIn("Kortingscode WELKOM5", text)
            self.assertIn("-€5,00", text)
        auth = _basic_auth("workshop", "secret-bench-pw")
        page = self.client.get(f"/vacuum/orders/{oid}?token={order['public_token']}")
        slip = self.client.get(f"/vacuum/admin/orders/{oid}/packing-slip", headers=auth)
        self.assertIn("-€5,00", page.text)
        self.assertIn("-€5,00", slip.text)
        self.assertIn("Discount code WELKOM5: -€5.00", self.client.get("/vacuum/admin?q=WELKOM5", headers=auth).text)

    def test_discount_use_limit_expiry_and_release_after_cancel(self):
        store = self.app.state.store
        self._discount("EENMALIG", "amount", 500, max_uses=1)
        first = self._order("EENMALIG")
        self.assertEqual(first.status_code, 200)
        held = self._order("EENMALIG")
        self.assertEqual(held.status_code, 422)
        self.assertIn("nog openstaat", held.json()["detail"][0])

        # Canceled or abandoned payments give the code back
        self._pay(first.json(), "canceled")
        second = self._order("EENMALIG").json()
        with store._tx() as conn:
            conn.execute("UPDATE orders SET created_at = '2026-01-01T00:00:00+00:00' WHERE order_id = ?", (second["order_id"],))
        third = self._order("EENMALIG")
        self.assertEqual(third.status_code, 200)
        self._pay(third.json())
        used = self._order("EENMALIG")
        self.assertIn("al gebruikt", used.json()["detail"][0])

        # The last use is re-checked while writing the order, not only before
        rule = store.get_discount_code("EENMALIG")
        kwargs = dict(
            config_dict={}, config_url="", preset_id=None, customized=False, quantity=1, unit_price_cents=1,
            subtotal_cents=1, shipping_cents=0, total_cents=1, vat_cents=0, language="en", customer_name="x",
            customer_email="x", street="x", house_number="1", postal_code="x", city="x",
        )
        self.assertEqual(rule["used_count"], 1)
        with self.assertRaises(domain.DiscountError):
            store.create_order(**kwargs, discount_code="EENMALIG")

        today = domain.shop_today()
        self._discount("VANDAAG", "amount", 500, expires_on=today.isoformat())
        self._discount("GISTEREN", "amount", 500, expires_on=(today - timedelta(days=1)).isoformat())
        self.assertEqual(self._order("VANDAAG").status_code, 200)
        self.assertIn("verlopen", self._order("GISTEREN").json()["detail"][0])

    def test_fully_discounted_order_skips_mollie_and_is_queued(self):
        self._discount("CADEAU", "amount", 10000, max_uses=1)
        # Shipping is never covered by an amount, so one adapter still costs 6.95
        part = self._order("CADEAU").json()
        self.assertEqual(part["total_cents"], 695)
        self._pay(part, "expired")
        calls = len(self.mollie_create_calls)
        resp = self._order("CADEAU", 4)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total_cents"], 0)
        self.assertIn(f"/orders/{data['order_id']}?token=", data["checkout_url"])
        self.assertEqual(len(self.mollie_create_calls), calls)
        self.assertEqual(len(self.mailer.sent_log), 2)
        order = self.app.state.store.get_order(data["order_id"])
        self.assertEqual((order["status"], order["render_status"]), ("paid", "queued"))
        self.assertTrue(asyncio.run(self.app.state.worker.process_one_job()))
        self.assertEqual(self._order("CADEAU", 4).status_code, 422)

    def test_discount_lookup_limits_guessing(self):
        self._discount("WELKOM5", "amount", 500)
        ok = self.client.post("/vacuum/api/discount", json={"code": "welkom5"})
        self.assertEqual(ok.json(), {"code": "WELKOM5", "kind": "amount", "value": 500, "min_subtotal_cents": 0})
        for n in range(15):
            miss = self.client.post("/vacuum/api/discount", json={"code": f"GUESS{n}", "lang": "en"})
            self.assertEqual(miss.status_code, 422)
        self.assertEqual(self.client.post("/vacuum/api/discount", json={"code": "WELKOM5"}).status_code, 429)
        self.assertEqual(self._order("WELKOM5").status_code, 429)
        self.assertEqual(self._order().status_code, 200)

    def test_admin_manages_discount_codes(self):
        self.assertEqual(self.client.get("/vacuum/admin/discounts").status_code, 401)
        self.assertEqual(self.client.post("/vacuum/admin/discounts/create", data={"kind": "shipping"}).status_code, 401)
        auth = _basic_auth("workshop", "secret-bench-pw")
        store = self.app.state.store

        def post(path: str, **data) -> str:
            return self.client.post(f"/vacuum/admin/discounts/{path}", data=data, headers=auth).text

        page = post("create", code="tien50", kind="amount", value="10,00", min_order="50", max_uses="3", expires_on="2099-12-31")
        self.assertIn("€10.00 off from €50.00", page)
        rule = store.get_discount_code("TIEN50")
        self.assertEqual(
            (rule["value"], rule["min_subtotal_cents"], rule["max_uses"], rule["expires_on"]), (1000, 5000, 3, "2099-12-31")
        )
        self.assertIn("already exists", post("create", code="TIEN50", kind="shipping"))
        self.assertIn("between 1 and 100", post("create", code="TEVEEL", kind="percent", value="150"))
        self.assertIn("not a valid amount", post("create", code="FOUT", kind="amount", value="vijf"))
        self.assertIn("An amount must be", post("create", code="LEEG", kind="amount"))

        post("create", kind="shipping", max_uses="1")
        random_code = next(d["code"] for d in store.list_discount_codes() if d["code"] != "TIEN50")
        self.assertRegex(random_code, r"^[2-9A-HJ-NP-Z]{4}-[2-9A-HJ-NP-Z]{4}$")

        post("TIEN50/update", kind="amount", value="10", min_order="50")  # active box not ticked
        self.assertIn("niet geldig", self._order("TIEN50", 4).json()["detail"][0])
        post("TIEN50/update", kind="amount", value="10", min_order="50", active="1")
        self.assertEqual(self._order("TIEN50", 4).status_code, 200)
        self.assertIn("only be switched off", post("TIEN50/delete"))
        self.assertIn("Deleted", post(f"{random_code}/delete"))
        self.assertEqual([d["code"] for d in store.list_discount_codes()], ["TIEN50"])

    def test_existing_database_gains_discount_columns(self):
        store = self.app.state.store
        with store._tx() as conn:
            conn.execute("DROP INDEX idx_orders_discount_code")
            conn.execute("ALTER TABLE orders DROP COLUMN discount_code")
            conn.execute("ALTER TABLE orders DROP COLUMN discount_cents")
            conn.execute("DROP TABLE discount_codes")
        store._init_db()
        self._discount("WELKOM5", "amount", 500)
        self.assertEqual(self._order("WELKOM5").status_code, 200)

    def test_tool_models_catalog_api_and_admin_crud(self):
        # 1) Public catalog API returns verified seeded brands & models
        api_r = self.client.get("/vacuum/api/models")
        self.assertEqual(api_r.status_code, 200)
        payload = api_r.json()
        models = payload["models"]
        brands = payload["brands"]
        self.assertGreaterEqual(len(models), 30)
        self.assertIn("Makita", brands)
        self.assertIn("Festool", brands)
        self.assertIn("Bosch Professional", brands)
        self.assertIn("DeWalt", brands)
        self.assertIn("Mirka", brands)
        self.assertIn("Kärcher", brands)
        self.assertIn("Miele", brands)
        self.assertIn("Numatic", brands)

        sp6000 = next((m for m in models if m["brand"] == "Makita" and m["model_number"] == "SP6000J"), None)
        self.assertIsNotNone(sp6000)
        self.assertEqual(sp6000["diameter_mm"], 35.0)
        self.assertEqual(sp6000["measurement"], "outer")

        bo5041 = next((m for m in models if m["brand"] == "Makita" and m["model_number"] == "BO5041"), None)
        self.assertIsNotNone(bo5041)
        self.assertEqual(bo5041["diameter_mm"], 31.0)
        self.assertEqual(bo5041["measurement"], "inner")

        # 2) Homepage configurator includes accessible hero & bottom model search comboboxes
        home = self.client.get("/vacuum/")
        self.assertEqual(home.status_code, 200)
        self.assertIn('id="hero-search"', home.text)
        self.assertIn('id="bottom-model-search"', home.text)
        self.assertIn('id="bottom-model-results"', home.text)

        # 3) /admin/models requires auth and displays editable catalog
        self.assertEqual(self.client.get("/vacuum/admin/models").status_code, 401)
        auth = _basic_auth("workshop", "secret-bench-pw")
        adm = self.client.get("/vacuum/admin/models", headers=auth)
        self.assertEqual(adm.status_code, 200)
        self.assertEqual(adm.headers.get("x-robots-tag"), "noindex, nofollow")
        self.assertIn("SP6000J", adm.text)
        self.assertIn("Henry HVR200", adm.text)

        # 4) Create new model via admin -> immediately available via /api/models
        cr = self.client.post(
            "/vacuum/admin/models/create",
            headers=auth,
            data={
                "brand": "Makita",
                "model_number": "TEST-9900",
                "diameter_mm": "36.5",
                "measurement": "inner",
                "length_mm": "26",
                "description_nl": "Test machine",
                "description_en": "Test tool",
                "notes": "Verified caliper test",
            },
            follow_redirects=False,
        )
        self.assertEqual(cr.status_code, 303)
        after_create = self.client.get("/vacuum/api/models").json()["models"]
        created = next((m for m in after_create if m["model_number"] == "TEST-9900"), None)
        self.assertIsNotNone(created)
        self.assertEqual(created["diameter_mm"], 36.5)
        self.assertEqual(created["measurement"], "inner")
        self.assertEqual(created["length_mm"], 26)
        mid = created["id"]

        # 5) Update model diameter, fit & deactivate -> hidden from public /api/models
        up = self.client.post(
            f"/vacuum/admin/models/{mid}/update",
            headers=auth,
            data={
                "brand": "Makita",
                "model_number": "TEST-9900",
                "diameter_mm": "37.2",
                "measurement": "outer",
                "length_mm": "30",
                "description_nl": "Test machine bijgewerkt",
                "description_en": "Test tool updated",
                "notes": "Updated note",
                "active": "",
            },
            follow_redirects=False,
        )
        self.assertEqual(up.status_code, 303)
        after_deact = self.client.get("/vacuum/api/models").json()["models"]
        self.assertIsNone(next((m for m in after_deact if m["id"] == mid), None))

        # Re-activate and verify updated diameter/fit
        up2 = self.client.post(
            f"/vacuum/admin/models/{mid}/update",
            headers=auth,
            data={
                "brand": "Makita",
                "model_number": "TEST-9900",
                "diameter_mm": "37.2",
                "measurement": "outer",
                "length_mm": "30",
                "description_nl": "Test machine bijgewerkt",
                "description_en": "Test tool updated",
                "notes": "Updated note",
                "active": "1",
            },
            follow_redirects=False,
        )
        self.assertEqual(up2.status_code, 303)
        after_react = self.client.get("/vacuum/api/models").json()["models"]
        updated = next((m for m in after_react if m["id"] == mid), None)
        self.assertIsNotNone(updated)
        self.assertEqual(updated["diameter_mm"], 37.2)
        self.assertEqual(updated["measurement"], "outer")

        # 6) Delete model via admin
        dl = self.client.post(
            f"/vacuum/admin/models/{mid}/delete",
            headers=auth,
            follow_redirects=False,
        )
        self.assertEqual(dl.status_code, 303)
        after_del = self.client.get("/vacuum/api/models").json()["models"]
        self.assertIsNone(next((m for m in after_del if m["id"] == mid), None))

    def test_descriptive_stl_download_filenames(self):
        from dataclasses import replace

        # 1) Festool CLEANTEC D27 -> Makita BO5041 (31mm slides over)
        cfg_ct = replace(
            domain.config_from_preset("festool-d27-to-32", lang="nl"),
            bottom_diameter=31.0,
            bottom_measurement="inner",
        )
        r1 = self.client.post(
            "/vacuum/api/stl",
            json={
                "configuration": cfg_ct.to_dict(),
                "bottom_brand": "Makita",
                "bottom_model": "BO5041",
            },
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(
            r1.headers.get("content-disposition"),
            'attachment; filename="Festool-Cleantec-D27_to_Makita-BO5041-31mm-over.stl"',
        )

        # 2) Dyson V6 -> Makita BO5041 with 30 deg bend & flush edge
        cfg_dy = replace(
            domain.config_from_preset("dyson-v6-to-32", lang="nl"),
            bottom_diameter=31.0,
            bottom_measurement="inner",
            angle=30.0,
            alignment="edge",
        )
        r2 = self.client.post(
            "/vacuum/api/stl",
            json={
                "configuration": cfg_dy.to_dict(),
                "bottom_brand": "Makita",
                "bottom_model": "BO5041",
            },
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(
            r2.headers.get("content-disposition"),
            'attachment; filename="Dyson-V6_to_Makita-BO5041-31mm-over_30deg_edge.stl"',
        )

        # 3) Direct domain helper checks for presets, umlauts & custom dimensions
        cfg_karcher = replace(
            domain.config_from_preset("karcher-wd-mv-dn35", lang="nl"),
            bottom_diameter=35.0,
            bottom_measurement="outer",
        )
        self.assertEqual(
            domain.build_stl_filename(cfg_karcher, bottom_brand="Kärcher", bottom_model="NT 30/1"),
            "Karcher-WD-35mm-in_to_Karcher-NT-30-1-35mm-in.stl"
            if cfg_karcher.top_measurement == "outer"
            else "Karcher-WD-35mm-over_to_Karcher-NT-30-1-35mm-in.stl",
        )
        cfg_plain = domain.Configuration(
            preset_id=None,
            top_style="tube",
            top_diameter=35.0,
            top_measurement="inner",
            bottom_diameter=25.4,
            bottom_measurement="inner",
            stopper_side="inside",
        )
        self.assertEqual(
            domain.build_stl_filename(cfg_plain, bottom_brand="Mirka", bottom_model="DEROS"),
            "35mm-over_to_Mirka-DEROS-25.4mm-over_stop-inside.stl",
        )

    def test_seo_adapters_combinations_directory(self):
        import re

        nl = self.client.get("/vacuum/adapters?lang=nl")
        self.assertEqual(nl.status_code, 200)
        self.assertIn("Festool CLEANTEC D27 naar Makita BO5041 adapter", nl.text)
        self.assertIn("Dyson V6 naar Makita BO5041 adapter", nl.text)
        self.assertIn("CollectionPage", nl.text)
        self.assertIn("ItemList", nl.text)

        en = self.client.get("/vacuum/adapters?lang=en")
        self.assertEqual(en.status_code, 200)
        self.assertIn("Festool CLEANTEC D27 to Makita BO5041 adapter", en.text)
        self.assertIn("Dyson V6 to Makita BO5041 adapter", en.text)

        # Verify the exact Makita BO5041 customization deep link works and carries brand & model params
        m_href = re.search(
            r'href="([^"]+top=cleantec[^"]+bd=31[^"]+bs=inner[^"]+brand=Makita[^"]+model=BO5041[^"]*)"',
            en.text,
        )
        self.assertIsNotNone(m_href, "Missing deep link for Festool CLEANTEC D27 to Makita BO5041")
        deep_url = m_href.group(1).replace("&amp;", "&")
        deep_resp = self.client.get(deep_url)
        self.assertEqual(deep_resp.status_code, 200)

        # Direct add-to-cart carries exactly the configuration the deep link opens, and is orderable
        self.assertIn(">Voeg toe aan winkelwagen</button>", nl.text)
        self.assertIn(">Open in configurator</a>", nl.text)
        self.assertNotIn("Open op maat", nl.text)
        self.assertIn(">Add to cart</button>", en.text)
        self.assertIn(">Open in customizer</a>", en.text)
        configs = [json.loads(html.unescape(c)) for c in re.findall(r'data-config="([^"]+)"', en.text)]
        self.assertEqual(len(configs), en.text.count('<div class="combo-card"'))
        deep_cfg, _ = domain.from_query_string(deep_url.split("?", 1)[1])
        self.assertIn(deep_cfg.to_dict(), configs)
        for cfg in configs:
            ev = domain.evaluate_cart([(domain.config_from_dict(cfg), 1)])
            self.assertTrue(ev.valid, ev.errors)
            self.assertEqual(ev.subtotal_cents, 1695)

        # Sitemap includes both NL and EN /adapters URLs
        sm = self.client.get("/vacuum/sitemap.xml")
        self.assertIn("/adapters?lang=nl", sm.text)
        self.assertIn("/adapters?lang=en", sm.text)

    def test_adapters_top_section_only_claims_best_sellers_from_paid_orders(self):
        def top_section():
            return self.client.get("/vacuum/adapters?lang=nl").text.split('id="top-combos"')[1].split("</section>")[0]

        self.assertIn("Uitgelichte combinaties", top_section())

        def combo(model, diameter):
            return {"configuration": {
                "preset_id": "festool-d27-to-32", "top_style": "cleantec", "bottom_diameter": diameter,
                "bottom_measurement": "inner", "bottom_brand": "Makita", "bottom_model": model,
            }, "quantity": 1}

        base = {k: v for k, v in self._order_payload().items() if k not in ("configuration", "quantity")}
        items = [combo("BO5041", 31), combo("DHS680", 40), combo("HS7601", 40)]
        for _ in range(2):
            r = self.client.post("/vacuum/api/orders", json={**base, "items": items})
            self.assertEqual(r.status_code, 200, r.text)
        store = self.app.state.store
        self.assertNotIn("Meest besteld", top_section(), "unpaid orders must not count")
        for order in store.list_orders():
            store.mark_paid_idempotent(order["mollie_payment_id"])
        top = top_section()
        self.assertIn("Meest besteld", top)
        self.assertEqual(top.count('<div class="combo-card"'), 3)
        self.assertIn("Festool CLEANTEC D27 naar Makita BO5041 adapter", top)

    def test_buyer_review_brief_improvements(self):
        # 1.1 Clear connection labels & live printed readout
        home = self.client.get("/vacuum/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Schuift eroverheen", home.text)
        self.assertIn("Schuift erin", home.text)
        self.assertIn("Slides over", home.text)
        self.assertIn("Slides in", home.text)
        self.assertNotIn("U meet de buitenkant (binnen Ø)", home.text)
        self.assertNotIn("U meet de binnenkant (buiten Ø)", home.text)
        self.assertIn('id="dl-vac-val"', home.text)
        self.assertIn('id="dl-mac-val"', home.text)

        # 1.2 Finished printed adapter photos served & linked
        self.assertIn('id="finished-examples"', home.text)
        for img_path in (
            "/vacuum/static/gallery/finished-cleantec-d27.jpg",
            "/vacuum/static/gallery/finished-32-to-35-reducer.jpg",
        ):
            r_img = self.client.get(img_path)
            self.assertEqual(r_img.status_code, 200)
            self.assertGreater(len(r_img.content), 100_000)

        # 1.3 No unconditional GTM script anywhere; consent banner & accurate privacy policy
        for pub_path in (
            "/vacuum/",
            "/vacuum/meetgids?lang=nl",
            "/vacuum/adapters?lang=nl",
            "/vacuum/blog?lang=nl",
            "/vacuum/contact?lang=nl",
            "/vacuum/privacy?lang=nl",
        ):
            r = self.client.get(pub_path)
            self.assertEqual(r.status_code, 200)
            self.assertNotIn('<script async src="https://www.googletagmanager.com/gtm.js', r.text)
            self.assertIn('id="cookie-consent-banner"', r.text)
            self.assertIn("vacuum_consent_v1", r.text)

        for lang in ("nl", "en"):
            priv = self.client.get(f"/vacuum/privacy?lang={lang}")
            self.assertEqual(priv.status_code, 200)
            self.assertNotIn("zonder advertentietrackers", priv.text.lower())
            self.assertNotIn("no advertising trackers", priv.text.lower())
            self.assertIn("GTM-PLHG9L2K", priv.text)
            self.assertIn("/api/telemetry", priv.text)

        # 1.4 Unified VAC-2026-0001 order-number format (zero MC-2026 leftovers)
        for p in (
            "/vacuum/retour-en-pasgarantie?lang=nl",
            "/vacuum/retour-en-pasgarantie?lang=en",
            "/vacuum/contact?lang=nl",
            "/vacuum/contact?lang=en",
        ):
            r = self.client.get(p)
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("MC-2026", r.text)
            self.assertIn("VAC-2026-0001", r.text)

        # 1.5 Shipping cost next to price & shipping countries before checkout address form
        self.assertIn("Shipping to the Netherlands: €6.95", home.text)
        self.assertIn('id="checkout-nl-banner"', home.text)

        # 2 & 3 Catalogue links on homepage + fixed /adapters filters, card text & empty state
        self.assertIn('id="nav-adapters"', home.text)
        self.assertIn('id="btn-all-combos"', home.text)
        self.assertIn("Merk en model bekend?", home.text)

        ad_nl = self.client.get("/vacuum/adapters?lang=nl")
        self.assertEqual(ad_nl.status_code, 200)
        self.assertIn("[hidden] { display: none !important; }", ad_nl.text)
        self.assertIn('id="brand-filter-pills"', ad_nl.text)
        self.assertIn("Meet zelf na", ad_nl.text)
        self.assertIn("vanaf €16,95", ad_nl.text)
        self.assertIn("insteeklengte 25 mm", ad_nl.text)
        self.assertIn("Adapter schuift over uw aansluiting", ad_nl.text)
        self.assertIn('id="adapter-empty-state"', ad_nl.text)

        # 4 Sticky mobile price + order summary above address + required terms checkbox
        self.assertIn('id="mob-price"', home.text)
        self.assertIn('id="c-terms-accept"', home.text)
        self.assertLess(home.text.index('id="checkout-summary"'), home.text.index('id="c-name"'))

    def test_design_handoff_acceptance_checks(self):
        import re

        # 1) Self-hosted fonts & design tokens served and preloaded; no CDN fonts or prototype runtime.js
        for asset in (
            "/vacuum/static/tokens.css",
            "/vacuum/static/fonts/fonts.css",
            "/vacuum/static/fonts/barlow-latin-400-normal.woff2",
            "/vacuum/static/fonts/barlow-semi-condensed-latin-600-normal.woff2",
            "/vacuum/static/fonts/ibm-plex-mono-latin-500-normal.woff2",
        ):
            r = self.client.get(asset)
            self.assertEqual(r.status_code, 200, f"{asset} failed")
            self.assertGreater(len(r.content), 200)

        for pub_path in (
            "/vacuum/",
            "/vacuum/meetgids?lang=nl",
            "/vacuum/meetgids?lang=en",
            "/vacuum/adapters?lang=nl",
            "/vacuum/blog?lang=nl",
            "/vacuum/contact?lang=nl",
            "/vacuum/privacy?lang=nl",
        ):
            r = self.client.get(pub_path)
            self.assertEqual(r.status_code, 200, f"{pub_path} failed")
            self.assertIn('<meta name="theme-color" content="#F1F0EB">', r.text)
            self.assertNotIn("fonts.googleapis.com", r.text)
            self.assertNotIn("runtime.js", r.text)

        # 2) Live catalog summary injected on homepage matches live SQLite models
        home = self.client.get("/vacuum/").text
        self.assertNotIn("___CATALOG_JSON___", home)
        self.assertNotIn("___BASE_PREFIX___", home)
        m_cat = re.search(r'<script type="application/json" id="catalog-summary-data">(.*?)</script>', home, re.S)
        self.assertIsNotNone(m_cat)
        cat_data = json.loads(m_cat.group(1))
        self.assertGreaterEqual(cat_data["total"], 150)
        brand_names = [b["brand"] for b in cat_data["brands"]]
        self.assertIn("Makita", brand_names)
        self.assertIn("Bosch Professional", brand_names)

        # 3) Dedicated /meetgids bilingual illustrated guide with all 6 photos + HowTo JSON-LD + sitemap
        for lang in ("nl", "en"):
            g = self.client.get(f"/vacuum/meetgids?lang={lang}")
            self.assertEqual(g.status_code, 200)
            self.assertIn('"@type": "HowTo"', g.text)
            for fname in (
                "slides-over.png",
                "slides-in.png",
                "tapered-port.png",
                "ruler-fallback.png",
                "cleantec-d27.png",
                "dyson-v6.png",
            ):
                self.assertIn(f"/static/guide/{fname}", g.text)
                img_r = self.client.get(f"/vacuum/static/guide/{fname}")
                self.assertEqual(img_r.status_code, 200, f"{fname} missing")
        sm = self.client.get("/vacuum/sitemap.xml").text
        self.assertIn("/meetgids?lang=nl", sm)
        self.assertIn("/meetgids?lang=en", sm)

        # 4) Kärcher consistency (ts=inner on /adapters matching karcher-wd-mv-dn35 preset) & URL filter support
        ad = self.client.get("/vacuum/adapters?lang=nl&brand=makita")
        self.assertEqual(ad.status_code, 200)
        self.assertIn("preset=karcher-wd-mv-dn35&amp;top=tube&amp;td=35&amp;ts=inner&amp;tl=30", ad.text)
        self.assertNotIn("preset=karcher-wd-mv-dn35&amp;top=tube&amp;td=35&amp;ts=outer", ad.text)
        self.assertIn('params.get("brand")', ad.text)
        self.assertIn('params.get("top")', ad.text)


if __name__ == "__main__":
    unittest.main()
