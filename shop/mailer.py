"""Bilingual (NL / EN) transactional HTML + plain-text emails via Resend API or SMTP."""

from __future__ import annotations

import asyncio
import html
import smtplib
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from typing import Any

import httpx

from shop import domain
from shop.config import Settings

_STOPPER_LABELS = {
    "nl": {"none": "Geen", "inside": "Binnen", "outside": "Buiten", "both": "Binnen & buiten"},
    "en": {"none": "None", "inside": "Inside", "outside": "Outside", "both": "Both"},
}


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _preset_display_name(preset_id: str | None, lang: str) -> str:
    if not preset_id:
        return "Eigen maten" if lang == "nl" else "Custom measurements"
    preset = domain.get_preset(preset_id)
    if preset and isinstance(preset.get("label"), dict):
        return str(preset["label"].get(lang) or preset_id)
    return preset_id


def _fmt_mm(val: float, lang: str) -> str:
    s = f"{val:.1f}"
    return s.replace(".", ",") if lang == "nl" else s


def _render_email_shell(
    *,
    settings: Settings,
    lang: str,
    preheader: str,
    badge_text: str,
    badge_bg: str,
    badge_fg: str,
    heading: str,
    lead_html: str,
    body_html: str,
    cta_label: str | None = None,
    cta_url: str | None = None,
) -> str:
    logo_url = settings.absolute_url("/apple-touch-icon.png")
    home_url = settings.absolute_url(f"/?lang={lang}")
    contact_url = settings.absolute_url(f"/contact?lang={lang}")
    returns_url = settings.absolute_url(f"/retour-en-pasgarantie?lang={lang}")
    terms_url = settings.absolute_url(f"/voorwaarden?lang={lang}")
    privacy_url = settings.absolute_url(f"/privacy?lang={lang}")
    legal = domain.LEGAL_COPY[lang]

    seller_parts = [f"{settings.shop_company_name} ({settings.shop_owner_name})", settings.shop_address]
    if settings.shop_kvk:
        seller_parts.append(f"KvK {settings.shop_kvk}")
    if settings.shop_btw_id:
        seller_parts.append(f"Btw-id {settings.shop_btw_id}")

    cta_block = ""
    if cta_label and cta_url:
        cta_block = f"""
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:24px 0 8px;">
            <tr>
              <td align="center" bgcolor="#1D5FD6" style="border-radius:8px;">
                <a href="{_esc(cta_url)}" target="_blank" style="display:inline-block;padding:13px 22px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;font-size:15px;font-weight:700;color:#FFFFFF;text-decoration:none;border-radius:8px;">{_esc(cta_label)}</a>
              </td>
            </tr>
          </table>
        """

    links_html = (
        f'<a href="{_esc(returns_url)}" style="color:#1D5FD6;text-decoration:none;font-weight:600;">{"Retour &amp; pasgarantie" if lang == "nl" else "Returns &amp; fit guarantee"}</a>'
        f' &nbsp;&middot;&nbsp; '
        f'<a href="{_esc(contact_url)}" style="color:#1D5FD6;text-decoration:none;font-weight:600;">Contact</a>'
        f' &nbsp;&middot;&nbsp; '
        f'<a href="{_esc(terms_url)}" style="color:#1D5FD6;text-decoration:none;font-weight:600;">{"Voorwaarden" if lang == "nl" else "Terms"}</a>'
        f' &nbsp;&middot;&nbsp; '
        f'<a href="{_esc(privacy_url)}" style="color:#1D5FD6;text-decoration:none;font-weight:600;">Privacy</a>'
    )

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{_esc(heading)} — {_esc(settings.shop_company_name)}</title>
</head>
<body style="margin:0;padding:0;background-color:#F2F5F8;color:#131B23;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;">{_esc(preheader)}</div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#F2F5F8;padding:24px 12px 40px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;background-color:#FFFFFF;border:1px solid #D8E0E8;border-radius:14px;overflow:hidden;">
          <!-- Dark Machined Slate Brand Header -->
          <tr>
            <td bgcolor="#16202A" style="background-color:#16202A;padding:22px 26px;border-bottom:3px solid #4EE6AE;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td valign="middle" style="width:48px;padding-right:14px;">
                    <a href="{_esc(home_url)}" target="_blank" style="text-decoration:none;">
                      <img src="{_esc(logo_url)}" width="42" height="42" alt="{_esc(settings.shop_company_name)}" style="display:block;width:42px;height:42px;border-radius:10px;border:1px solid #2A3948;">
                    </a>
                  </td>
                  <td valign="middle">
                    <a href="{_esc(home_url)}" target="_blank" style="text-decoration:none;color:#F8FAFC;font-size:20px;font-weight:800;letter-spacing:-0.02em;display:block;line-height:1.15;">vacuumadapter.com</a>
                    <span style="color:#9EB0C2;font-size:13px;font-weight:500;display:block;margin-top:3px;">by Meloen Creations</span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Main Content -->
          <tr>
            <td style="padding:26px 26px 24px;">
              <div style="margin:0 0 12px;">
                <span style="display:inline-block;background-color:{badge_bg};color:{badge_fg};font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11px;font-weight:700;letter-spacing:0.06em;padding:5px 10px;border-radius:6px;">{_esc(badge_text)}</span>
              </div>
              <h1 style="margin:0 0 10px;font-size:26px;line-height:1.2;font-weight:800;color:#16202A;letter-spacing:-0.025em;">{_esc(heading)}</h1>
              <p style="margin:0 0 22px;font-size:15px;line-height:1.6;color:#3B4A59;">{lead_html}</p>
              {body_html}
              {cta_block}
            </td>
          </tr>

          <!-- Fit Guarantee Callout -->
          <tr>
            <td style="padding:0 26px 24px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#E8F6F0;border-left:4px solid #0F7A52;border-radius:8px;">
                <tr>
                  <td style="padding:14px 16px;font-size:13.5px;line-height:1.55;color:#144332;">
                    <strong style="display:block;margin-bottom:3px;font-size:14px;color:#0F7A52;">{"30 dagen pasgarantie" if lang == "nl" else "30-day fit guarantee"}</strong>
                    {_esc(legal['reprint'])}
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Footer & Seller Details -->
          <tr>
            <td bgcolor="#F7F9FB" style="background-color:#F7F9FB;border-top:1px solid #D8E0E8;padding:18px 26px 22px;">
              <p style="margin:0 0 10px;font-size:13px;line-height:1.5;color:#131B23;">{links_html}</p>
              <p style="margin:0 0 8px;font-size:12.5px;line-height:1.55;color:#526170;">
                {_esc(" · ".join(seller_parts))}<br>
                {"Vragen? Mail naar" if lang == "nl" else "Questions? Email"} <a href="mailto:{_esc(settings.shop_support_email)}" style="color:#1D5FD6;text-decoration:none;font-weight:600;">{_esc(settings.shop_support_email)}</a>.
              </p>
              <p style="margin:0;font-size:11.5px;line-height:1.5;color:#6C7C8C;">
                {_esc(legal['safety'])}<br>
                {_esc(legal['trademark'])}
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _spec_row(label: str, value_html: str, *, last: bool = False) -> str:
    border = "" if last else "border-bottom:1px solid #E6ECF2;"
    return f"""
      <tr>
        <td style="padding:10px 0;{border}font-size:12.5px;font-weight:600;color:#526170;width:36%;vertical-align:top;">{_esc(label)}</td>
        <td style="padding:10px 0 10px 12px;{border}font-size:14px;font-weight:600;color:#131B23;vertical-align:top;">{value_html}</td>
      </tr>
    """


def render_confirmation_email(order: dict[str, Any], settings: Settings) -> tuple[str, str, str]:
    """Return (subject, plain_text_body, html_body) for a paid order confirmation email."""
    lang = "en" if order.get("language") == "en" else "nl"
    items = domain.order_items(order)
    multi = len(items) > 1
    legal = domain.LEGAL_COPY[lang]
    total_str = domain.format_eur(order["total_cents"], lang)
    subtotal_str = domain.format_eur(order["subtotal_cents"], lang)
    vat_str = domain.format_eur(order["vat_cents"], lang)
    ship_str = (
        ("Gratis" if lang == "nl" else "Free")
        if order["shipping_cents"] == 0
        else domain.format_eur(order["shipping_cents"], lang)
    )
    discount = domain.discount_summary(order, lang)
    discount_plain = f"{discount[0]}: {discount[1]}\n" if discount else ""
    discount_row = (
        _spec_row(
            discount[0],
            f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(discount[1])}</span>',
        )
        if discount
        else ""
    )
    is_free = order["total_cents"] == 0
    country = domain.country_name(order["country"], lang)
    order_url = settings.absolute_url(f"/orders/{order['order_id']}?token={order['public_token']}")

    seller_bits = [f"{settings.shop_company_name} ({settings.shop_owner_name})", settings.shop_address]
    if settings.shop_kvk:
        seller_bits.append(f"KvK: {settings.shop_kvk}")
    if settings.shop_btw_id:
        seller_bits.append(f"BTW: {settings.shop_btw_id}")

    item_details = []
    for idx, it in enumerate(items, start=1):
        it_cfg = domain.config_from_dict(it["config"])
        t_desc, b_desc = domain.describe_ends_bilingual(it_cfg, lang=lang)
        p_label = _preset_display_name(it.get("preset_id"), lang)
        c_note = (
            (" (aangepast)" if lang == "nl" else " (customized)")
            if it.get("customized") and it.get("preset_id")
            else ""
        )
        stopper_lbl = _STOPPER_LABELS[lang].get(it_cfg.stopper_side, it_cfg.stopper_side)
        wall_s = f"{_fmt_mm(it_cfg.wall_thickness, lang)} mm"
        item_details.append(
            {
                "idx": idx,
                "qty": int(it.get("quantity", 1)),
                "sub_str": domain.format_eur(int(it.get("subtotal_cents", 0)), lang),
                "preset_full": f"{p_label}{c_note}",
                "top_desc": t_desc,
                "bottom_desc": b_desc,
                "wall_str": wall_s,
                "angle": it_cfg.angle,
                "stopper_label": stopper_lbl,
            }
        )

    if lang == "en":
        subject = f"Order confirmed: {order['order_id']} — {settings.shop_company_name}"
        if not multi:
            d0 = item_details[0]
            plain_items = (
                f"Starting point: {d0['preset_full']}\n"
                f"Top end: {d0['top_desc']}\n"
                f"Bottom end: {d0['bottom_desc']}\n"
                f"Wall / angle / stopper: {d0['wall_str']} / {d0['angle']:g}° / {d0['stopper_label']}\n"
                f"Material & quantity: PETG, {order['quantity']}x\n"
            )
            rows = "".join([
                _spec_row("Order number", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14px;background:#F2F5F8;padding:3px 7px;border-radius:5px;color:#16202A;">{_esc(order["order_id"])}</span>'),
                _spec_row("Configuration", _esc(d0["preset_full"])),
                _spec_row("Top end", _esc(d0["top_desc"])),
                _spec_row("Bottom end", _esc(d0["bottom_desc"])),
                _spec_row("Wall / bend / stopper", _esc(f"{d0['wall_str']} · {d0['angle']:g}° · {d0['stopper_label']}")),
                _spec_row("Quantity & material", _esc(f"{order['quantity']}× industrial PETG")),
                _spec_row("Subtotal", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(subtotal_str)}</span>'),
                discount_row,
                _spec_row(f"Shipping ({settings.shop_carrier})", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(ship_str)}</span>', last=True),
            ])
        else:
            plain_blocks = []
            html_rows = [
                _spec_row("Order number", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14px;background:#F2F5F8;padding:3px 7px;border-radius:5px;color:#16202A;">{_esc(order["order_id"])}</span>'),
            ]
            for d in item_details:
                plain_blocks.append(
                    f"Adapter #{d['idx']} ({d['qty']}x PETG — {d['sub_str']}):\n"
                    f"  Configuration: {d['preset_full']}\n"
                    f"  Top end: {d['top_desc']}\n"
                    f"  Bottom end: {d['bottom_desc']}\n"
                    f"  Wall / angle / stopper: {d['wall_str']} / {d['angle']:g}° / {d['stopper_label']}\n"
                )
                html_rows.append(
                    _spec_row(
                        f"Adapter #{d['idx']} ({d['qty']}×)",
                        f'<div style="margin-bottom:3px;"><strong>{_esc(d["preset_full"])}</strong> &middot; <span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#1D5FD6;">{_esc(d["sub_str"])}</span></div>'
                        f'<div style="font-size:12.5px;font-weight:500;color:#526170;line-height:1.45;">Top: {_esc(d["top_desc"])}<br>Bottom: {_esc(d["bottom_desc"])}<br>{_esc(d["wall_str"])} &middot; {d["angle"]:g}&deg; &middot; {_esc(d["stopper_label"])}</div>',
                    )
                )
            plain_items = "\n".join(plain_blocks) + f"Total quantity: {order['quantity']}x PETG\n"
            html_rows.append(_spec_row("Subtotal", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(subtotal_str)}</span>'))
            html_rows.append(discount_row)
            html_rows.append(_spec_row(f"Shipping ({settings.shop_carrier})", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(ship_str)}</span>', last=True))
            rows = "".join(html_rows)

        plain = (
            f"Hi {order['customer_name']},\n\n"
            f"Thank you for your order! We have received your {'order' if is_free else 'payment'} and queued your custom PETG adapter{'s' if multi else ''} for production.\n\n"
            f"Order ID: {order['order_id']}\n"
            f"{plain_items}"
            f"Subtotal: {subtotal_str}\n"
            f"{discount_plain}"
            f"Shipping ({settings.shop_carrier}, {country}): {ship_str}\n"
            f"Total paid: {total_str} (incl. 21% VAT: {vat_str})\n\n"
            f"Shipping address:\n"
            f"{order['customer_name']}\n"
            f"{order['street']} {order['house_number']}\n"
            f"{order['postal_code']} {order['city']}, {country}\n\n"
            f"View your order: {order_url}\n\n"
            f"{legal['lead_time']}\n\n"
            f"{legal['reprint']}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{' | '.join(seller_bits)}\n"
            f"Questions? Reply to {settings.shop_support_email}\n"
        )
        body_html = f"""
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#FFFFFF;margin-bottom:18px;">
            <tr>
              <td style="padding:14px 18px 4px;font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;">{"Adapter specifications" if multi else "Adapter specification"}</td>
            </tr>
            <tr>
              <td style="padding:2px 18px 6px;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{rows}</table>
              </td>
            </tr>
            <tr>
              <td bgcolor="#F7F9FB" style="background-color:#F7F9FB;border-top:1px solid #D8E0E8;padding:13px 18px;border-radius:0 0 10px 10px;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                  <tr>
                    <td style="font-size:14px;font-weight:700;color:#16202A;">Total paid <span style="font-weight:500;color:#526170;font-size:12.5px;">(incl. 21% VAT: {_esc(vat_str)})</span></td>
                    <td align="right" style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:20px;font-weight:800;color:#1D5FD6;">{_esc(total_str)}</td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>

          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;">
            <tr>
              <td style="padding:14px 18px;">
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:6px;">Shipping address ({_esc(settings.shop_carrier)}, {_esc(country)})</div>
                <div style="font-size:14.5px;line-height:1.55;color:#131B23;">
                  <strong>{_esc(order['customer_name'])}</strong><br>
                  {_esc(order['street'])} {_esc(order['house_number'])}<br>
                  {_esc(order['postal_code'])} {_esc(order['city'])}, {_esc(country)}
                </div>
                <div style="margin-top:8px;font-size:13px;font-weight:600;color:#0F7A52;">{_esc(legal['lead_time'])}</div>
              </td>
            </tr>
          </table>
        """
        html_body = _render_email_shell(
            settings=settings,
            lang=lang,
            preheader=f"Order {order['order_id']} confirmed — custom PETG adapter{'s' if multi else ''} printed to order and shipped via {settings.shop_carrier}.",
            badge_text="PAYMENT CONFIRMED",
            badge_bg="#E8F6F0",
            badge_fg="#0F7A52",
            heading=f"Thank you, {order['customer_name']}!",
            lead_html=f"We have received your {'order' if is_free else 'payment'} and queued your custom PETG vacuum adapter{'s' if multi else ''} for production. You will receive another email as soon as your parcel is handed over to PostNL.",
            body_html=body_html,
            cta_label="View order & reopen configuration",
            cta_url=order_url,
        )
    else:
        subject = f"Bestelling bevestigd: {order['order_id']} — {settings.shop_company_name}"
        if not multi:
            d0 = item_details[0]
            plain_items = (
                f"Uitvoering: {d0['preset_full']}\n"
                f"Bovenkant: {d0['top_desc']}\n"
                f"Onderkant: {d0['bottom_desc']}\n"
                f"Wand / hoek / stopper: {d0['wall_str']} / {d0['angle']:g}° / {d0['stopper_label']}\n"
                f"Materiaal & aantal: PETG, {order['quantity']}x\n"
            )
            rows = "".join([
                _spec_row("Bestelnummer", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14px;background:#F2F5F8;padding:3px 7px;border-radius:5px;color:#16202A;">{_esc(order["order_id"])}</span>'),
                _spec_row("Uitvoering", _esc(d0["preset_full"])),
                _spec_row("Bovenkant", _esc(d0["top_desc"])),
                _spec_row("Onderkant", _esc(d0["bottom_desc"])),
                _spec_row("Wand / hoek / stopper", _esc(f"{d0['wall_str']} · {d0['angle']:g}° · {d0['stopper_label']}")),
                _spec_row("Aantal & materiaal", _esc(f"{order['quantity']}× slagvast PETG")),
                _spec_row("Subtotaal", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(subtotal_str)}</span>'),
                discount_row,
                _spec_row(f"Verzending ({settings.shop_carrier})", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(ship_str)}</span>', last=True),
            ])
        else:
            plain_blocks = []
            html_rows = [
                _spec_row("Bestelnummer", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14px;background:#F2F5F8;padding:3px 7px;border-radius:5px;color:#16202A;">{_esc(order["order_id"])}</span>'),
            ]
            for d in item_details:
                plain_blocks.append(
                    f"Adapter #{d['idx']} ({d['qty']}x PETG — {d['sub_str']}):\n"
                    f"  Uitvoering: {d['preset_full']}\n"
                    f"  Bovenkant: {d['top_desc']}\n"
                    f"  Onderkant: {d['bottom_desc']}\n"
                    f"  Wand / hoek / stopper: {d['wall_str']} / {d['angle']:g}° / {d['stopper_label']}\n"
                )
                html_rows.append(
                    _spec_row(
                        f"Adapter #{d['idx']} ({d['qty']}×)",
                        f'<div style="margin-bottom:3px;"><strong>{_esc(d["preset_full"])}</strong> &middot; <span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#1D5FD6;">{_esc(d["sub_str"])}</span></div>'
                        f'<div style="font-size:12.5px;font-weight:500;color:#526170;line-height:1.45;">Boven: {_esc(d["top_desc"])}<br>Onder: {_esc(d["bottom_desc"])}<br>{_esc(d["wall_str"])} &middot; {d["angle"]:g}&deg; &middot; {_esc(d["stopper_label"])}</div>',
                    )
                )
            plain_items = "\n".join(plain_blocks) + f"Totaal aantal: {order['quantity']}x PETG\n"
            html_rows.append(_spec_row("Subtotaal", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(subtotal_str)}</span>'))
            html_rows.append(discount_row)
            html_rows.append(_spec_row(f"Verzending ({settings.shop_carrier})", f'<span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(ship_str)}</span>', last=True))
            rows = "".join(html_rows)

        plain = (
            f"Beste {order['customer_name']},\n\n"
            f"Bedankt voor uw bestelling! Wij hebben uw {'bestelling' if is_free else 'betaling'} ontvangen en uw PETG-adapter{'s staan' if multi else ' staat'} klaar voor productie.\n\n"
            f"Bestelnummer: {order['order_id']}\n"
            f"{plain_items}"
            f"Subtotaal: {subtotal_str}\n"
            f"{discount_plain}"
            f"Verzending ({settings.shop_carrier}, {country}): {ship_str}\n"
            f"Totaal betaald: {total_str} (incl. 21% btw: {vat_str})\n\n"
            f"Verzendadres:\n"
            f"{order['customer_name']}\n"
            f"{order['street']} {order['house_number']}\n"
            f"{order['postal_code']} {order['city']}, {country}\n\n"
            f"Bekijk uw bestelling: {order_url}\n\n"
            f"{legal['lead_time']}\n\n"
            f"{legal['reprint']}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{' | '.join(seller_bits)}\n"
            f"Vragen? Mail naar {settings.shop_support_email}\n"
        )
        body_html = f"""
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#FFFFFF;margin-bottom:18px;">
            <tr>
              <td style="padding:14px 18px 4px;font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;">{"Specificaties van uw adapters" if multi else "Specificaties van uw adapter"}</td>
            </tr>
            <tr>
              <td style="padding:2px 18px 6px;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{rows}</table>
              </td>
            </tr>
            <tr>
              <td bgcolor="#F7F9FB" style="background-color:#F7F9FB;border-top:1px solid #D8E0E8;padding:13px 18px;border-radius:0 0 10px 10px;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                  <tr>
                    <td style="font-size:14px;font-weight:700;color:#16202A;">Totaal betaald <span style="font-weight:500;color:#526170;font-size:12.5px;">(incl. 21% btw: {_esc(vat_str)})</span></td>
                    <td align="right" style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:20px;font-weight:800;color:#1D5FD6;">{_esc(total_str)}</td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>

          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;">
            <tr>
              <td style="padding:14px 18px;">
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:6px;">Verzendadres ({_esc(settings.shop_carrier)}, {_esc(country)})</div>
                <div style="font-size:14.5px;line-height:1.55;color:#131B23;">
                  <strong>{_esc(order['customer_name'])}</strong><br>
                  {_esc(order['street'])} {_esc(order['house_number'])}<br>
                  {_esc(order['postal_code'])} {_esc(order['city'])}, {_esc(country)}
                </div>
                <div style="margin-top:8px;font-size:13px;font-weight:600;color:#0F7A52;">{_esc(legal['lead_time'])}</div>
              </td>
            </tr>
          </table>
        """
        html_body = _render_email_shell(
            settings=settings,
            lang=lang,
            preheader=f"Bestelling {order['order_id']} bevestigd — professioneel op maat gemaakt in PETG en verzonden via {settings.shop_carrier}.",
            badge_text="BETALING ONTVANGEN",
            badge_bg="#E8F6F0",
            badge_fg="#0F7A52",
            heading=f"Bedankt voor uw bestelling, {order['customer_name']}!",
            lead_html=f"Wij hebben uw {'bestelling' if is_free else 'betaling'} ontvangen en uw op maat gemaakte PETG-stofzuigeradapter{'s staan' if multi else ' staat'} klaar voor productie. Zodra uw pakket op de post gaat, ontvangt u direct een verzendbericht.",
            body_html=body_html,
            cta_label="Bekijk bestelling & open configuratie",
            cta_url=order_url,
        )
    return subject, plain, html_body


def render_posted_email(order: dict[str, Any], settings: Settings) -> tuple[str, str, str]:
    """Return (subject, plain_text_body, html_body) for a dispatched order email."""
    lang = "en" if order.get("language") == "en" else "nl"
    legal = domain.LEGAL_COPY[lang]
    tracking = (order.get("tracking_code") or "").strip()
    order_url = settings.absolute_url(f"/orders/{order['order_id']}?token={order['public_token']}")

    if lang == "en":
        subject = f"Your adapter is on the way: {order['order_id']}"
        track_line = f"Track & trace ({settings.shop_carrier}): {tracking}\n\n" if tracking else ""
        plain = (
            f"Hi {order['customer_name']},\n\n"
            f"Your custom PETG vacuum adapter ({order['order_id']}) has been dispatched via {settings.shop_carrier}.\n\n"
            f"{track_line}"
            f"Please check the fit on receipt. {legal['reprint']}\n\n"
            f"View your order: {order_url}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{settings.shop_company_name} — {settings.shop_support_email}\n"
        )
        track_card = (
            f"""
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;margin-bottom:14px;">
              <tr>
                <td style="padding:14px 18px;">
                  <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:4px;">{_esc(settings.shop_carrier)} Track &amp; Trace</div>
                  <div style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:16px;font-weight:700;color:#16202A;">{_esc(tracking)}</div>
                </td>
              </tr>
            </table>
            """
            if tracking
            else ""
        )
        body_html = f"""
          {track_card}
          <p style="margin:0;font-size:14.5px;line-height:1.6;color:#3B4A59;">
            Please test the fit as soon as your parcel arrives. If anything feels too tight or too loose, reply directly to this email with your order number <strong style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(order['order_id'])}</strong> and we will help you sort it out.
          </p>
        """
        html_body = _render_email_shell(
            settings=settings,
            lang=lang,
            preheader=f"Your custom adapter ({order['order_id']}) is on its way via {settings.shop_carrier}.",
            badge_text=f"SHIPPED · {settings.shop_carrier.upper()}",
            badge_bg="#EBF2FE",
            badge_fg="#1D5FD6",
            heading=f"Your adapter is on the way!",
            lead_html=f"Hi {_esc(order['customer_name'])}, your custom PETG vacuum adapter (<strong style=\"font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;\">{_esc(order['order_id'])}</strong>) has been handed over to {_esc(settings.shop_carrier)}.",
            body_html=body_html,
            cta_label="View order details",
            cta_url=order_url,
        )
    else:
        subject = f"Uw adapter is verzonden: {order['order_id']}"
        track_line = f"Track & trace ({settings.shop_carrier}): {tracking}\n\n" if tracking else ""
        plain = (
            f"Beste {order['customer_name']},\n\n"
            f"Uw op maat gemaakte PETG-stofzuigeradapter ({order['order_id']}) is verzonden via {settings.shop_carrier}.\n\n"
            f"{track_line}"
            f"Controleer bij ontvangst direct de passing. {legal['reprint']}\n\n"
            f"Bekijk uw bestelling: {order_url}\n\n"
            f"{legal['safety']}\n"
            f"{legal['trademark']}\n\n"
            f"{settings.shop_company_name} — {settings.shop_support_email}\n"
        )
        track_card = (
            f"""
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;margin-bottom:14px;">
              <tr>
                <td style="padding:14px 18px;">
                  <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:4px;">{_esc(settings.shop_carrier)} Track &amp; Trace</div>
                  <div style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:16px;font-weight:700;color:#16202A;">{_esc(tracking)}</div>
                </td>
              </tr>
            </table>
            """
            if tracking
            else ""
        )
        body_html = f"""
          {track_card}
          <p style="margin:0;font-size:14.5px;line-height:1.6;color:#3B4A59;">
            Controleer bij ontvangst gerust direct de passing. Zit de adapter toch te strak of te ruim? Beantwoord deze e-mail met uw bestelnummer <strong style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{_esc(order['order_id'])}</strong>, dan lossen we het samen op.
          </p>
        """
        html_body = _render_email_shell(
            settings=settings,
            lang=lang,
            preheader=f"Uw op maat gemaakte adapter ({order['order_id']}) is onderweg via {settings.shop_carrier}.",
            badge_text=f"VERZONDEN · {settings.shop_carrier.upper()}",
            badge_bg="#EBF2FE",
            badge_fg="#1D5FD6",
            heading="Uw adapter is verzonden!",
            lead_html=f"Beste {_esc(order['customer_name'])}, uw op maat gemaakte PETG-stofzuigeradapter (<strong style=\"font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;\">{_esc(order['order_id'])}</strong>) is aangeboden bij {_esc(settings.shop_carrier)}.",
            body_html=body_html,
            cta_label="Bekijk bestelgegevens",
            cta_url=order_url,
        )
    return subject, plain, html_body


_CONTACT_TOPIC_LABELS = {
    "nl": {
        "model_request": "Specifiek model / stofzuiger aanvragen",
        "shipping_country": "Verzending naar een ander land",
        "payment_question": "Vraag over betaling of factuur",
        "measuring_help": "Hulp bij het opmeten",
        "existing_order": "Bestaande bestelling of pasgarantie",
        "other": "Overige vraag",
    },
    "en": {
        "model_request": "Request a specific vacuum / tool model",
        "shipping_country": "Shipping to another country",
        "payment_question": "Payment or invoice question",
        "measuring_help": "Help with measuring",
        "existing_order": "Existing order or fit guarantee",
        "other": "Other question",
    },
}


def render_contact_confirmation_email(
    msg_row: dict[str, Any], settings: Settings
) -> tuple[str, str, str]:
    lang = "en" if str(msg_row.get("language", "nl")).lower() == "en" else "nl"
    topic_key = str(msg_row.get("topic") or "other")
    topic_lbl = _CONTACT_TOPIC_LABELS[lang].get(topic_key, topic_key)
    msg_id = msg_row.get("id", "")
    name = str(msg_row.get("name") or "")
    country = str(msg_row.get("country") or "").strip()
    model_ref = str(msg_row.get("model_or_order") or "").strip()
    message_text = str(msg_row.get("message") or "").strip()
    home_url = settings.absolute_url(f"/?lang={lang}")

    summary_rows: list[tuple[str, str]] = [
        ("Topic" if lang == "en" else "Onderwerp", topic_lbl),
    ]
    if country:
        summary_rows.append(("Country" if lang == "en" else "Land", country))
    if model_ref:
        summary_rows.append(
            ("Model / order no." if lang == "en" else "Model / bestelnummer", model_ref)
        )

    rows_html = ""
    for k, v in summary_rows:
        rows_html += (
            f'<tr>'
            f'<td style="padding:7px 0;font-size:13px;color:#526170;vertical-align:top;width:155px;">{_esc(k)}</td>'
            f'<td style="padding:7px 0;font-size:13.5px;font-weight:600;color:#16202A;vertical-align:top;">{_esc(v)}</td>'
            f'</tr>'
        )

    msg_html_block = _esc(message_text).replace("\n", "<br>")
    plain_meta = "\n".join(f"{k}: {v}" for k, v in summary_rows)

    if lang == "en":
        subject = f"We received your message (#{msg_id}) — vacuumadapter.com"
        plain = (
            f"Hi {name},\n\n"
            f"Thank you for contacting vacuumadapter.com. We have received your message "
            f"(reference #{msg_id}) and will get back to you by email.\n\n"
            f"Your inquiry:\n"
            f"{plain_meta}\n\n"
            f"Message:\n{message_text}\n\n"
            f"Want to add a photo or extra measurement? Simply reply to this email.\n\n"
            f"Best regards,\n"
            f"{settings.shop_company_name} — {settings.shop_support_email}\n"
            f"{home_url}\n"
        )
        body_html = f"""
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;margin-bottom:14px;">
            <tr>
              <td style="padding:14px 18px;">
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:6px;">Your message (#{_esc(msg_id)})</div>
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{rows_html}</table>
                <div style="margin-top:10px;padding-top:10px;border-top:1px solid #E2E8F0;font-size:14px;line-height:1.6;color:#16202A;">{msg_html_block}</div>
              </td>
            </tr>
          </table>
          <p style="margin:0;font-size:14px;line-height:1.6;color:#3B4A59;">
            Want to add a photo of your vacuum port or an extra measurement? Simply reply directly to this email.
          </p>
        """
        html_body = _render_email_shell(
            settings=settings,
            lang="en",
            preheader=f"We received your contact inquiry (#{msg_id}) and will reply by email.",
            badge_text=f"MESSAGE RECEIVED · #{msg_id}",
            badge_bg="#E8F5EE",
            badge_fg="#0F6B3E",
            heading="We received your message",
            lead_html=f"Hi {_esc(name)}, thank you for reaching out. We have received your inquiry and will reply to you by email.",
            body_html=body_html,
            cta_label="Open adapter configurator",
            cta_url=home_url,
        )
    else:
        subject = f"We hebben uw bericht ontvangen (#{msg_id}) — vacuumadapter.com"
        plain = (
            f"Beste {name},\n\n"
            f"Bedankt voor uw bericht aan vacuumadapter.com. Wij hebben uw vraag goed ontvangen "
            f"(referentie #{msg_id}) en antwoorden u per e-mail.\n\n"
            f"Uw aanvraag:\n"
            f"{plain_meta}\n\n"
            f"Bericht:\n{message_text}\n\n"
            f"Wilt u nog een foto van uw aansluiting of een extra maat meesturen? "
            f"Beantwoord dan gerust direct deze e-mail.\n\n"
            f"Met vriendelijke groet,\n"
            f"{settings.shop_company_name} — {settings.shop_support_email}\n"
            f"{home_url}\n"
        )
        body_html = f"""
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;margin-bottom:14px;">
            <tr>
              <td style="padding:14px 18px;">
                <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:6px;">Uw bericht (#{_esc(msg_id)})</div>
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{rows_html}</table>
                <div style="margin-top:10px;padding-top:10px;border-top:1px solid #E2E8F0;font-size:14px;line-height:1.6;color:#16202A;">{msg_html_block}</div>
              </td>
            </tr>
          </table>
          <p style="margin:0;font-size:14px;line-height:1.6;color:#3B4A59;">
            Wilt u nog een foto van uw stofzuigeraansluiting of een extra maat meesturen? Beantwoord gerust direct deze e-mail.
          </p>
        """
        html_body = _render_email_shell(
            settings=settings,
            lang="nl",
            preheader=f"Uw bericht (#{msg_id}) is ontvangen. Wij antwoorden u per e-mail.",
            badge_text=f"BERICHT ONTVANGEN · #{msg_id}",
            badge_bg="#E8F5EE",
            badge_fg="#0F6B3E",
            heading="We hebben uw bericht ontvangen",
            lead_html=f"Beste {_esc(name)}, bedankt voor uw bericht. Wij hebben uw aanvraag goed ontvangen en nemen per e-mail contact met u op.",
            body_html=body_html,
            cta_label="Open adapterconfigurator",
            cta_url=home_url,
        )
    return subject, plain, html_body


def render_contact_inquiry_email(
    msg_row: dict[str, Any], settings: Settings
) -> tuple[str, str, str]:
    topic_key = str(msg_row.get("topic") or "other")
    topic_lbl = _CONTACT_TOPIC_LABELS["nl"].get(topic_key, topic_key)
    msg_id = msg_row.get("id", "")
    admin_url = settings.absolute_url("/admin/messages")
    subject = f"[vacuumadapter.com] #{msg_id} {topic_lbl} — {msg_row['name']}"
    country = str(msg_row.get("country") or "—")
    model_ref = str(msg_row.get("model_or_order") or "—")
    lang_code = str(msg_row.get("language") or "nl").upper()
    ip_addr = str(msg_row.get("ip_address") or "—")
    message_text = str(msg_row.get("message") or "").strip()

    plain = (
        f"Nieuw bericht via het contactformulier op vacuumadapter.com (#{msg_id}):\n\n"
        f"Onderwerp: {topic_lbl}\n"
        f"Naam: {msg_row['name']}\n"
        f"E-mail: {msg_row['email']}\n"
        f"Land: {country}\n"
        f"Model / bestelnummer: {model_ref}\n"
        f"Taal / IP: {lang_code} / {ip_addr}\n\n"
        f"Bericht:\n{message_text}\n\n"
        f"Beantwoorden kan direct via Reply, of bekijk in admin:\n{admin_url}\n"
    )
    meta_rows = [
        ("Onderwerp", topic_lbl),
        ("Naam", str(msg_row["name"])),
        ("E-mail", str(msg_row["email"])),
        ("Land", country),
        ("Model / bestelnummer", model_ref),
        ("Taal / IP", f"{lang_code} · {ip_addr}"),
    ]
    rows_html = "".join(
        f'<tr>'
        f'<td style="padding:6px 0;font-size:13px;color:#526170;vertical-align:top;width:155px;">{_esc(k)}</td>'
        f'<td style="padding:6px 0;font-size:13.5px;font-weight:600;color:#16202A;vertical-align:top;">{_esc(v)}</td>'
        f'</tr>'
        for k, v in meta_rows
    )
    msg_html_block = _esc(message_text).replace("\n", "<br>")
    body_html = f"""
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#F7F9FB;margin-bottom:14px;">
        <tr>
          <td style="padding:14px 18px;">
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{rows_html}</table>
          </td>
        </tr>
      </table>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #D8E0E8;border-radius:10px;background-color:#FFFFFF;">
        <tr>
          <td style="padding:16px 18px;">
            <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#526170;margin-bottom:8px;">Inhoud van het bericht</div>
            <div style="font-size:14.5px;line-height:1.65;color:#16202A;">{msg_html_block}</div>
          </td>
        </tr>
      </table>
    """
    html_body = _render_email_shell(
        settings=settings,
        lang="nl",
        preheader=f"{msg_row['name']} ({topic_lbl}): {message_text[:90]}",
        badge_text=f"CONTACTAANVRAAG · #{msg_id}",
        badge_bg="#EBF2FE",
        badge_fg="#1D5FD6",
        heading=f"Nieuw contactbericht van {msg_row['name']}",
        lead_html=f"Beantwoord deze e-mail direct (<strong>Reply-To</strong> staat op {_esc(msg_row['email'])}) of beheer de aanvraag in het admin-overzicht.",
        body_html=body_html,
        cta_label="Open in admin-inbox",
        cta_url=admin_url,
    )
    return subject, plain, html_body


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

    async def send(
        self,
        *,
        to_email: str,
        subject: str,
        body: str,
        html_body: str | None = None,
        reply_to: str | None = None,
    ) -> str:
        record = {"to": to_email, "subject": subject, "body": body}
        if html_body:
            record["html"] = html_body
        if reply_to:
            record["reply_to"] = reply_to
        if self.settings.resend_api_key:
            payload: dict[str, Any] = {
                "from": self.settings.email_from,
                "to": [to_email],
                "subject": subject,
                "text": body,
            }
            if html_body:
                payload["html"] = html_body
            if reply_to:
                payload["reply_to"] = reply_to
            async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {self.settings.resend_api_key}"},
                    json=payload,
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"Resend failed ({resp.status_code}): {resp.text[:200]}")
            record["provider"] = "resend"
            self.sent_log.append(record)
            return "resend"

        if self.settings.smtp_host:
            await asyncio.to_thread(self._send_smtp, to_email, subject, body, html_body, reply_to)
            record["provider"] = "smtp"
            self.sent_log.append(record)
            return "smtp"

        record["provider"] = "sink"
        self.sent_log.append(record)
        return "sink"

    def _send_smtp(
        self,
        to_email: str,
        subject: str,
        body: str,
        html_body: str | None = None,
        reply_to: str | None = None,
    ) -> None:
        _, from_addr = parseaddr(self.settings.email_from)
        domain_part = from_addr.split("@", 1)[1] if "@" in from_addr else "meloencreations.com"
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.settings.email_from
        msg["To"] = to_email
        effective_reply_to = (reply_to or self.settings.shop_support_email or "").strip()
        if effective_reply_to:
            msg["Reply-To"] = effective_reply_to
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain=domain_part)
        msg.set_content(body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")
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
        subject, body, html_body = render_confirmation_email(order, self.settings)
        return await self.send(
            to_email=order["customer_email"],
            subject=subject,
            body=body,
            html_body=html_body,
        )

    async def send_workshop_new_order_alert(self, order: dict[str, Any]) -> str:
        target = (self.settings.shop_support_email or "").strip()
        if not target:
            return "skipped"
        items = domain.order_items(order)
        total_str = domain.format_eur(order["total_cents"], "nl")
        discount = domain.discount_summary(order, "nl")
        discount_note = f" ({discount[0]}: {discount[1]})" if discount else ""
        admin_url = self.settings.absolute_url("/admin")
        subject = f"Nieuwe betaalde bestelling: {order['order_id']} ({total_str})"
        item_lines = []
        for idx, it in enumerate(items, start=1):
            it_cfg = domain.config_from_dict(it["config"])
            top_desc, bottom_desc = domain.describe_ends_bilingual(it_cfg, lang="nl")
            prefix = f"Adapter #{idx} ({int(it.get('quantity', 1))}x): " if len(items) > 1 else ""
            item_lines.append(f"{prefix}Bovenkant: {top_desc}\n{prefix}Onderkant: {bottom_desc}")
        body = (
            f"Er is een nieuwe betaalde bestelling binnengekomen:\n\n"
            f"Bestelnummer: {order['order_id']}\n"
            f"Klant: {order['customer_name']} ({order['customer_email']})\n"
            f"Adres: {order['street']} {order['house_number']}, {order['postal_code']} {order['city']}, {domain.country_name(order['country'])}\n"
            + "\n".join(item_lines)
            + f"\nAantal & materiaal: {order['quantity']}x PETG ({len(items)} ontwerp{'en' if len(items) > 1 else ''}) | Totaal: {total_str}{discount_note}\n\n"
            f"Open werkplaats-admin voor STL & pakbon:\n{admin_url}\n"
        )
        return await self.send(to_email=target, subject=subject, body=body)

    async def send_order_posted(self, order: dict[str, Any]) -> str:
        subject, body, html_body = render_posted_email(order, self.settings)
        return await self.send(
            to_email=order["customer_email"],
            subject=subject,
            body=body,
            html_body=html_body,
        )

    async def send_contact_inquiry(self, msg_row: dict[str, Any]) -> str:
        target = (self.settings.shop_support_email or "").strip()
        if not target:
            return "skipped"
        subject, body, html_body = render_contact_inquiry_email(msg_row, self.settings)
        return await self.send(
            to_email=target,
            subject=subject,
            body=body,
            html_body=html_body,
            reply_to=msg_row["email"],
        )

    async def send_contact_confirmation(self, msg_row: dict[str, Any]) -> str:
        recipient = (msg_row.get("email") or "").strip()
        if not recipient:
            return "skipped"
        subject, body, html_body = render_contact_confirmation_email(msg_row, self.settings)
        return await self.send(
            to_email=recipient,
            subject=subject,
            body=body,
            html_body=html_body,
            reply_to=(self.settings.shop_support_email or "").strip() or None,
        )
