"""Bilingual (NL / EN) transactional emails via Resend API (httpx) with SMTP fallback."""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from typing import Any

import httpx

from shop import domain
from shop.config import Settings


def render_confirmation_email(order: dict[str, Any], settings: Settings) -> tuple[str, str]:
    lang = "en" if order.get("language") == "en" else "nl"
    cfg = domain.config_from_dict(order["config"])
    top_desc, bottom_desc = domain.describe_ends_bilingual(cfg, lang=lang)
    legal = domain.LEGAL_COPY[lang]
    total_str = domain.format_eur(order["total_cents"], lang)
    vat_str = domain.format_eur(order["vat_cents"], lang)
    ship_str = (
        ("Gratis" if lang == "nl" else "Free")
        if order["shipping_cents"] == 0
        else domain.format_eur(order["shipping_cents"], lang)
    )
    custom_note = (
        (" (aangepast t.o.v. preset)" if lang == "nl" else " (customized from preset)")
        if order["customized"] and order.get("preset_id")
        else ""
    )
    seller_bits = [settings.shop_company_name, settings.shop_address]
    if settings.shop_kvk:
        seller_bits.append(f"KvK: {settings.shop_kvk}")
    if settings.shop_btw_id:
        seller_bits.append(f"BTW: {settings.shop_btw_id}")

    if lang == "en":
        subject = f"Order confirmed: {order['order_id']} — {settings.shop_company_name}"
        body = (
            f"Hi {order['customer_name']},\n\n"
            f"Thank you for your order! We have received your payment and queued your PETG adapter for printing.\n\n"
            f"Order ID: {order['order_id']}\n"
            f"Preset: {order.get('preset_id') or 'Custom measurements'}{custom_note}\n"
            f"Top end: {top_desc}\n"
            f"Bottom end: {bottom_desc}\n"
            f"Wall / angle / stopper: {cfg.wall_thickness:.1f} mm / {cfg.angle:g} deg / {cfg.stopper_side}\n"
            f"Material & quantity: PETG, {order['quantity']}x\n"
            f"Shipping (NL): {ship_str}\n"
            f"Total paid: {total_str} (incl. 21% VAT: {vat_str})\n\n"
            f"Shipping address:\n"
            f"{order['customer_name']}\n"
            f"{order['street']} {order['house_number']}\n"
            f"{order['postal_code']} {order['city']}, Netherlands\n\n"
            f"{legal['lead_time']}\n\n"
            f"{legal['reprint']}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{' | '.join(seller_bits)}\n"
            f"Questions? Reply to {settings.shop_support_email}\n"
        )
    else:
        subject = f"Bestelling bevestigd: {order['order_id']} — {settings.shop_company_name}"
        body = (
            f"Beste {order['customer_name']},\n\n"
            f"Bedankt voor uw bestelling! Wij hebben uw betaling ontvangen en uw PETG-adapter staat klaar om geprint te worden.\n\n"
            f"Bestelnummer: {order['order_id']}\n"
            f"Startpunt: {order.get('preset_id') or 'Eigen maten'}{custom_note}\n"
            f"Bovenkant: {top_desc}\n"
            f"Onderkant: {bottom_desc}\n"
            f"Wand / hoek / stopper: {f'{cfg.wall_thickness:.1f}'.replace('.', ',')} mm / {cfg.angle:g}° / {cfg.stopper_side}\n"
            f"Materiaal & aantal: PETG, {order['quantity']}x\n"
            f"Verzending (NL): {ship_str}\n"
            f"Totaal betaald: {total_str} (incl. 21% btw: {vat_str})\n\n"
            f"Verzendadres:\n"
            f"{order['customer_name']}\n"
            f"{order['street']} {order['house_number']}\n"
            f"{order['postal_code']} {order['city']}, Nederland\n\n"
            f"{legal['lead_time']}\n\n"
            f"{legal['reprint']}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{' | '.join(seller_bits)}\n"
            f"Vragen? Mail naar {settings.shop_support_email}\n"
        )
    return subject, body


def render_posted_email(order: dict[str, Any], settings: Settings) -> tuple[str, str]:
    lang = "en" if order.get("language") == "en" else "nl"
    legal = domain.LEGAL_COPY[lang]
    tracking = (order.get("tracking_code") or "").strip()
    if lang == "en":
        subject = f"Your adapter is on the way: {order['order_id']}"
        track_line = f"Track & trace: {tracking}\n\n" if tracking else ""
        body = (
            f"Hi {order['customer_name']},\n\n"
            f"Your custom PETG vacuum adapter ({order['order_id']}) has been posted.\n\n"
            f"{track_line}"
            f"Please check the fit on receipt. {legal['reprint']}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{settings.shop_company_name} — {settings.shop_support_email}\n"
        )
    else:
        subject = f"Uw adapter is verzonden: {order['order_id']}"
        track_line = f"Track & trace: {tracking}\n\n" if tracking else ""
        body = (
            f"Beste {order['customer_name']},\n\n"
            f"Uw op maat geprinte PETG-stofzuigeradapter ({order['order_id']}) is verzonden.\n\n"
            f"{track_line}"
            f"Controleer bij ontvangst direct de passing. {legal['reprint']}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{settings.shop_company_name} — {settings.shop_support_email}\n"
        )
    return subject, body


class Mailer:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self._transport = transport
        self.sent_log: list[dict[str, str]] = []

    async def send(self, *, to_email: str, subject: str, body: str) -> str:
        record = {"to": to_email, "subject": subject, "body": body}
        if self.settings.resend_api_key:
            async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {self.settings.resend_api_key}"},
                    json={
                        "from": self.settings.email_from,
                        "to": [to_email],
                        "subject": subject,
                        "text": body,
                    },
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"Resend failed ({resp.status_code}): {resp.text[:200]}")
            record["provider"] = "resend"
            self.sent_log.append(record)
            return "resend"

        if self.settings.smtp_host:
            await asyncio.to_thread(self._send_smtp, to_email, subject, body)
            record["provider"] = "smtp"
            self.sent_log.append(record)
            return "smtp"

        record["provider"] = "sink"
        self.sent_log.append(record)
        return "sink"

    def _send_smtp(self, to_email: str, subject: str, body: str) -> None:
        _, from_addr = parseaddr(self.settings.email_from)
        domain_part = from_addr.split("@", 1)[1] if "@" in from_addr else "meloencreations.com"
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.settings.email_from
        msg["To"] = to_email
        if self.settings.shop_support_email:
            msg["Reply-To"] = self.settings.shop_support_email
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain=domain_part)
        msg.set_content(body)
        if self.settings.smtp_port == 465:
            with smtplib.SMTP_SSL(self.settings.smtp_host, self.settings.smtp_port, timeout=15) as smtp:
                if self.settings.smtp_username:
                    smtp.login(self.settings.smtp_username, self.settings.smtp_password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=15) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
                if self.settings.smtp_username:
                    smtp.login(self.settings.smtp_username, self.settings.smtp_password)
                smtp.send_message(msg)

    async def send_order_confirmation(self, order: dict[str, Any]) -> str:
        subject, body = render_confirmation_email(order, self.settings)
        return await self.send(to_email=order["customer_email"], subject=subject, body=body)

    async def send_workshop_new_order_alert(self, order: dict[str, Any]) -> str:
        target = (self.settings.shop_support_email or "").strip()
        if not target:
            return "skipped"
        cfg = domain.config_from_dict(order["config"])
        top_desc, bottom_desc = domain.describe_ends_bilingual(cfg, lang="nl")
        total_str = domain.format_eur(order["total_cents"], "nl")
        admin_url = self.settings.absolute_url("/admin")
        subject = f"Nieuwe betaalde bestelling: {order['order_id']} ({total_str})"
        body = (
            f"Er is een nieuwe betaalde bestelling binnengekomen:\n\n"
            f"Bestelnummer: {order['order_id']}\n"
            f"Klant: {order['customer_name']} ({order['customer_email']})\n"
            f"Adres: {order['street']} {order['house_number']}, {order['postal_code']} {order['city']}\n"
            f"Bovenkant: {top_desc}\n"
            f"Onderkant: {bottom_desc}\n"
            f"Aantal & materiaal: {order['quantity']}x PETG | Totaal: {total_str}\n\n"
            f"Open werkplaats-admin voor STL & pakbon:\n{admin_url}\n"
        )
        return await self.send(to_email=target, subject=subject, body=body)

    async def send_order_posted(self, order: dict[str, Any]) -> str:
        subject, body = render_posted_email(order, self.settings)
        return await self.send(to_email=order["customer_email"], subject=subject, body=body)
