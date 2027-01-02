"""Server-rendered mobile-first HTML views for Order Return Page, /admin, /admin/activity, and Packing Slip."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any
from urllib.parse import urlencode, urlparse

from shop import chrome, consent, domain
from shop.config import Settings

BASE_STYLE = """
  :root {
    --ink: #131b23; --muted: #526170; --line: #d8e0e8;
    --paper: #f2f5f8; --card: #ffffff; --well: #f7f9fb;
    --slate: #16202a; --green: #1d5fd6; --green-dark: #154ab0; --green-tint: #ebf2fe;
    --emerald: #0f7a52; --emerald-tint: #e8f6f0;
    --purple: #6941c6; --purple-bg: #f4f0ff;
    --warn: #b85d14; --warn-bg: #fdf3e7; --danger: #b42318; --danger-bg: #fef3f2;
  }
  * { box-sizing: border-box; }
  html, body { max-width: 100%; overflow-x: hidden; }
  body { margin: 0; background: var(--paper); color: var(--ink); font: 15px/1.5 "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
  main { max-width: 1160px; margin: 0 auto; padding: 18px 16px 64px; }
  h1, h2, h3 { margin: 0 0 8px; color: var(--slate); letter-spacing: -0.02em; }
  a { color: var(--green); }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px; margin-bottom: 14px; }
  .mono { font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace; font-variant-numeric: tabular-nums; }
  .badge { display: inline-flex; align-items: center; padding: 4px 8px; border-radius: 5px; font: 700 11px/1.1 "IBM Plex Mono", ui-monospace, Menlo, monospace; text-transform: uppercase; letter-spacing: 0.03em; white-space: nowrap; }
  .badge.paid, .badge.ready, .badge.posted, .badge.order_paid, .badge.success { background: var(--emerald-tint); color: var(--emerald); }
  .badge.pending_payment, .badge.queued, .badge.rendering, .badge.printing, .badge.order_created, .badge.blocked { background: var(--warn-bg); color: var(--warn); }
  .badge.failed, .badge.canceled, .badge.expired { background: var(--danger-bg); color: var(--danger); }
  .badge.reprint, .badge.stl_download { background: var(--green-tint); color: var(--green-dark); }
  .badge.cart_add { background: var(--purple-bg); color: var(--purple); }
  .badge.creator_try { background: #eef2f6; color: #334155; }
  .chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 999px; background: var(--well); border: 1px solid var(--line); font-size: 12px; color: var(--muted); text-decoration: none; }
  a.chip:hover { border-color: var(--green); color: var(--green); }
  a.btn, button.btn {
    display: inline-flex; align-items: center; justify-content: center; gap: 6px;
    min-height: 38px; padding: 7px 12px; border-radius: 8px; border: 1px solid var(--line);
    background: var(--card); color: var(--ink); text-decoration: none; cursor: pointer; font: 600 13px/1.2 inherit;
  }
  a.btn.primary, button.btn.primary { background: var(--green); border-color: var(--green); color: #fff; }
  a.btn:hover, button.btn:hover { border-color: var(--green); }
  a.btn.sm, button.btn.sm { min-height: 32px; padding: 5px 10px; font-size: 12.5px; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 10px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; font-size: 13.5px; }
  th { font-size: 12px; font-weight: 700; color: var(--muted); }
  input[type="text"], input[type="search"], input[type="number"], select {
    padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px; font: inherit; font-size: 14px;
    background: #fff; color: var(--ink); min-height: 38px; max-width: 100%;
  }
  .topbar { background: var(--slate); color: #f8fafc; border-bottom: 2px solid #4ee6ae; }
  .topbar-inner { max-width: 1160px; margin: 0 auto; padding: 12px 16px; display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
  .topbar-brand { display: flex; align-items: center; gap: 10px; text-decoration: none; color: #f8fafc; }
  .topbar-mark { width: 30px; height: 30px; border-radius: 7px; background: var(--green); display: inline-flex; align-items: center; justify-content: center; font: 700 12px/1 "IBM Plex Mono", monospace; flex: none; }
  .topbar-name { font-weight: 700; font-size: 14.5px; letter-spacing: -0.01em; line-height: 1.2; }
  .topbar-sub { font-size: 12px; color: #94a3b8; }
  .topbar-nav { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .topbar-nav a {
    display: inline-flex; align-items: center; min-height: 34px; padding: 6px 12px; border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.2); color: #e2e8f0; text-decoration: none; font-size: 13px; font-weight: 600;
  }
  .topbar-nav a:hover { border-color: #fff; background: rgba(255,255,255,0.08); }
  .topbar-nav a.active { background: #4ee6ae; color: #0c261d; border-color: #4ee6ae; font-weight: 700; }

  /* Filter tabs & KPIs */
  .tabs { display: flex; gap: 6px; overflow-x: auto; padding-bottom: 4px; margin-bottom: 12px; -webkit-overflow-scrolling: touch; }
  .tabs a { flex: none; padding: 7px 12px; border: 1px solid var(--line); border-radius: 999px; background: var(--card); color: var(--ink); text-decoration: none; font-weight: 600; font-size: 13px; white-space: nowrap; }
  .tabs a.active { background: var(--slate); color: #fff; border-color: var(--slate); }

  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)); gap: 10px; margin-bottom: 14px; }
  .kpi-card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
  .kpi-label { font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }
  .kpi-val { font: 800 22px/1.2 "IBM Plex Mono", ui-monospace, monospace; color: var(--slate); margin-top: 4px; }
  .kpi-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }

  /* Mobile-first Order Cards */
  .order-list { display: grid; gap: 14px; }
  .order-card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }
  .order-card-head {
    background: var(--well); border-bottom: 1px solid var(--line); padding: 12px 14px;
    display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; flex-wrap: wrap;
  }
  .order-head-left { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .order-id { font: 800 15.5px/1.2 "IBM Plex Mono", ui-monospace, monospace; color: var(--slate); }
  .order-head-right { text-align: right; }
  .order-total { font: 800 16px/1.2 "IBM Plex Mono", ui-monospace, monospace; color: var(--green); }
  .order-date { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .order-card-body { padding: 14px; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr); gap: 14px; }
  .order-section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 6px; }
  .customer-box { background: var(--well); border: 1px solid var(--line); border-radius: 9px; padding: 11px 12px; font-size: 13.5px; }
  .customer-box a { word-break: break-all; }
  .item-stack { display: grid; gap: 8px; }
  .item-box { border: 1px solid var(--line); border-radius: 9px; padding: 10px 12px; background: #fff; }
  .item-box-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 4px; }
  .item-meta { font-size: 12.5px; color: var(--muted); line-height: 1.45; }
  .item-files { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .order-card-foot { border-top: 1px solid var(--line); padding: 12px 14px; background: #fafcfe; display: grid; gap: 10px; }
  .actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .post-form { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .post-form input[type="text"] { flex: 1 1 180px; }
  details summary { cursor: pointer; font-weight: 700; font-size: 13px; color: var(--green-dark); padding: 4px 0; }

  /* Activity Filters & Demand Cards */
  .search-bar { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
  .search-bar input { flex: 1 1 220px; }
  .filter-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; align-items: end; }
  .filter-field label { display: block; font-size: 11.5px; font-weight: 700; color: var(--muted); margin-bottom: 4px; text-transform: uppercase; letter-spacing: 0.04em; }
  .filter-field select, .filter-field input { width: 100%; }
  .filter-field.full { grid-column: 1 / -1; }

  .group-list, .event-list { display: grid; gap: 10px; }
  .demand-card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
  .demand-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; flex-wrap: wrap; }
  .demand-title { font-weight: 700; font-size: 14.5px; color: var(--slate); word-break: break-word; }
  .demand-sub { font-size: 12.5px; color: var(--muted); margin-top: 2px; }
  .bar-track { height: 6px; border-radius: 999px; background: #e8eef4; overflow: hidden; margin: 8px 0; }
  .bar-fill { height: 100%; background: var(--green); border-radius: 999px; }
  .stat-pills { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
  .stat-pill { font: 600 12px/1.2 "IBM Plex Mono", ui-monospace, monospace; padding: 4px 8px; border-radius: 6px; background: var(--well); border: 1px solid var(--line); color: var(--ink); }
  .stat-pill.paid { background: var(--emerald-tint); border-color: #b7e4d1; color: var(--emerald); }
  .stat-pill.stl { background: var(--green-tint); border-color: #c7dafa; color: var(--green-dark); }
  .stat-pill.cart { background: var(--purple-bg); border-color: #ddd6fe; color: var(--purple); }
  .stat-pill.ord { background: var(--warn-bg); border-color: #f7d9b4; color: var(--warn); }

  @media (max-width: 760px) {
    main { padding: 14px 12px 56px; }
    .order-card-body { grid-template-columns: 1fr; }
    .order-head-right { text-align: left; width: 100%; display: flex; justify-content: space-between; align-items: baseline; border-top: 1px dashed var(--line); padding-top: 8px; margin-top: 2px; }
    .topbar-sub { display: none; }
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .post-form button { width: 100%; }
  }
"""


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _fmt_ts(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%d %b %H:%M UTC")
    except ValueError:
        return str(iso_str)[:16]


def _short_ref(ref: str | None) -> str:
    if not ref:
        return ""
    try:
        parsed = urlparse(ref)
        host = (parsed.netloc or "").lower()
        if not host or "vacuumadapter.com" in host or "meloencreations.com" in host:
            return ""
        return host
    except Exception:  # noqa: BLE001
        return ""


def _render_admin_topbar(settings: Settings, active: str) -> str:
    base = settings.external_path_prefix
    return f"""
      <header class="topbar">
        <div class="topbar-inner">
          <a class="topbar-brand" href="{_esc(base)}/admin">
            <span class="topbar-mark">VA</span>
            <div>
              <div class="topbar-name">Workshop Admin — {_esc(settings.shop_company_name)}</div>
              <div class="topbar-sub">Orders, STL/SCAD production files &amp; market demand insights</div>
            </div>
          </a>
          <nav class="topbar-nav">
            <a href="{_esc(base)}/admin" class="{"active" if active == "orders" else ""}">Orders</a>
            <a href="{_esc(base)}/admin/models" class="{"active" if active == "models" else ""}">Models</a>
            <a href="{_esc(base)}/admin/discounts" class="{"active" if active == "discounts" else ""}">Discounts</a>
            <a href="{_esc(base)}/admin/messages" class="{"active" if active == "messages" else ""}">Messages</a>
            <a href="{_esc(base)}/admin/activity" class="{"active" if active == "activity" else ""}">Market &amp; Activity</a>
            <a href="{_esc(base)}/admin/security" class="{"active" if active == "security" else ""}">Security</a>
            <a href="{_esc(base)}/">← Shop</a>
          </nav>
        </div>
      </header>
    """


# Customer order page, on top of the shop's shared chrome.CHROME_CSS
ORDER_STYLE = """
  .order-page { max-width: 820px; margin: 0 auto; padding: clamp(32px, 5vw, 64px) 20px clamp(48px, 6vw, 88px); }
  .mono { font-family: var(--font-num); font-weight: 500; font-variant-numeric: tabular-nums; }
  .order-status { display: inline-block; margin: 0 0 14px; padding: 4px 8px; border: 1.5px solid var(--green); color: var(--green); font: 600 14px/1.3 var(--font-num); }
  .order-page h1 { margin: 0 0 14px; font: 600 clamp(36px, 5vw, 52px)/1.05 var(--font-head); letter-spacing: -0.01em; text-wrap: balance; }
  .order-lead { margin: 0 0 28px; max-width: 60ch; font-size: 18px; overflow-wrap: break-word; }
  .order-table { width: 100%; border: var(--rule); border-collapse: collapse; background: var(--field); }
  .order-table th, .order-table td { padding: 13px 18px; border-bottom: 1px solid var(--hairline); text-align: left; vertical-align: top; overflow-wrap: break-word; }
  .order-table th { width: 36%; font-size: 15px; font-weight: 500; color: var(--ink-2); }
  .order-table td { overflow-wrap: anywhere; }
  .order-items-label { margin-bottom: 8px; font-size: 15px; font-weight: 500; color: var(--ink-2); }
  .order-table .total th, .order-table .total td { border-top: var(--rule); border-bottom: var(--rule); background: var(--panel); color: var(--ink); }
  .order-table .total td { font-size: 22px; font-weight: 600; line-height: 1.2; }
  .order-table tr:last-child th, .order-table tr:last-child td { border-bottom: 0; }
  .order-item + .order-item { margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--hairline); }
  .order-item-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 12px; }
  .order-item-head strong { font-weight: 600; }
  .order-item-end { font-size: 15px; color: var(--ink-2); }
  .order-item a { display: inline-block; padding: 8px 0; font-size: 15px; font-weight: 500; }
  .order-actions { display: flex; flex-wrap: wrap; gap: 12px; margin: 24px 0 28px; }
  a.btn { display: inline-flex; align-items: center; justify-content: center; min-height: 60px; padding: 8px 22px; border: var(--rule); color: var(--ink); font-size: 17px; font-weight: 600; text-align: center; text-decoration: none; }
  a.btn:hover { background: var(--ink); color: var(--paper); }
  a.btn.primary { background: var(--orange); font-size: 20px; }
  a.btn.primary:hover { background: #ff7935; color: var(--ink); }
  .order-note { margin: 0; max-width: 68ch; font-size: 15px; color: var(--ink-2); }
  @media (max-width: 600px) {
    .order-table th, .order-table td { padding: 12px 14px; }
    .order-actions a.btn { flex: 1 1 auto; }
    .order-actions a.btn.primary { flex-basis: 100%; }
  }
"""

# Status shown above the headline once an order is paid
PAID_STATUS_LABELS = {
    "nl": {"paid": "Betaald", "printing": "In productie", "posted": "Verzonden", "reprint": "Herdruk"},
    "en": {"paid": "Paid", "printing": "In production", "posted": "Shipped", "reprint": "Reprint"},
}

# Headline and reason per unpaid status on the order page
UNPAID_COPY = {
    "nl": {
        "canceled": ("Betaling geannuleerd", "U heeft de betaling geannuleerd. Er is niets afgeschreven."),
        "expired": ("Betaling verlopen", "De tijd om te betalen is verstreken."),
        "failed": ("Betaling mislukt", "De betaling is niet gelukt."),
    },
    "en": {
        "canceled": ("Payment canceled", "You canceled the payment. Nothing was charged."),
        "expired": ("Payment expired", "The time to pay ran out."),
        "failed": ("Payment failed", "The payment did not go through."),
    },
}


def render_order_return_page(order: dict[str, Any], settings: Settings) -> str:
    lang = "en" if order.get("language") == "en" else "nl"
    items = domain.order_items(order)
    legal = domain.LEGAL_COPY[lang]
    status = order["status"]
    total_str = domain.format_eur(order["total_cents"], lang)
    base = settings.external_path_prefix
    discount = domain.discount_summary(order, lang)
    discount_row = (
        f'<tr><th>{_esc(discount[0])}</th><td class="mono">{_esc(discount[1])}</td></tr>' if discount else ""
    )

    if status in ("paid", "printing", "posted", "reprint"):
        headline = "Betaling ontvangen — bedankt!" if lang == "nl" else "Payment received — thank you!"
        if order["total_cents"] == 0:
            headline = "Bestelling ontvangen — bedankt!" if lang == "nl" else "Order received — thank you!"
        lead = (
            f"We hebben uw bestelling ontvangen en een bevestiging gestuurd naar {_esc(order['customer_email'])}. {legal['lead_time']}"
            if lang == "nl"
            else f"We received your order and sent a confirmation to {_esc(order['customer_email'])}. {legal['lead_time']}"
        )
        poll_script = '<script>try{localStorage.removeItem("vacuum_cart_v1");localStorage.removeItem("vacuum_checkout_v1");localStorage.removeItem("vacuum_discount_v1");}catch(e){}</script>'
    elif status == "pending_payment":
        headline = "Betaling wordt bevestigd..." if lang == "nl" else "Confirming your payment..."
        lead = (
            "Een ogenblik geduld terwijl we de status bij uw bank controleren."
            if lang == "nl"
            else "One moment while we confirm the payment with your bank."
        )
        poll_script = """<script>
          setTimeout(() => location.reload(), 2500);
        </script>"""
    else:
        headline, reason = UNPAID_COPY[lang].get(status, UNPAID_COPY[lang]["failed"])
        lead = (
            f"{reason} Uw gegevens zijn bewaard in deze browser, dus u kunt het direct opnieuw proberen."
            if lang == "nl"
            else f"{reason} Your details are saved in this browser, so you can try again right away."
        )
        # The checkout saved the buyer's details in their own browser before sending them to Mollie.
        # Do not write them from here: anyone with this link would get them in their browser too.
        poll_script = ""

    is_unpaid_retry = status in ("canceled", "expired", "failed")
    if len(items) == 1:
        cfg = domain.config_from_dict(items[0]["config"])
        top_desc, bottom_desc = domain.describe_ends_bilingual(cfg, lang=lang)
        items_rows = f"""
          <tr><th>{"Bovenkant" if lang == "nl" else "Top end"}</th><td>{_esc(top_desc)}</td></tr>
          <tr><th>{"Onderkant" if lang == "nl" else "Bottom end"}</th><td>{_esc(bottom_desc)}</td></tr>
          <tr><th>{"Aantal & materiaal" if lang == "nl" else "Quantity & material"}</th><td>{order['quantity']}× PETG</td></tr>
        """
        retry_sep = "&" if "?" in (order["config_url"] or "") else "?"
        if is_unpaid_retry:
            reopen_href = f"{base}/{order['config_url']}{retry_sep}checkout=1"
            reopen_label = "Betaling opnieuw proberen" if lang == "nl" else "Try payment again"
        else:
            reopen_href = f"{base}/{order['config_url']}"
            reopen_label = "Open configuratie" if lang == "nl" else "Reopen configuration"
        reopen_btn = f'<a class="btn primary" href="{_esc(reopen_href)}">{reopen_label}</a>'
    else:
        item_blocks = []
        for idx, it in enumerate(items, start=1):
            it_cfg = domain.config_from_dict(it["config"])
            t_desc, b_desc = domain.describe_ends_bilingual(it_cfg, lang=lang)
            it_sub = domain.format_eur(int(it.get("subtotal_cents", 0)), lang)
            it_link = f"{base}/{it.get('config_url', '')}"
            item_blocks.append(f"""
              <div class="order-item">
                <div class="order-item-head">
                  <strong>Adapter #{idx} · {int(it.get('quantity', 1))}× PETG</strong>
                  <span class="mono">{_esc(it_sub)}</span>
                </div>
                <div class="order-item-end">{"Boven" if lang == "nl" else "Top"}: {_esc(t_desc)}</div>
                <div class="order-item-end">{"Onder" if lang == "nl" else "Bottom"}: {_esc(b_desc)}</div>
                <a href="{_esc(it_link)}">{"Open deze configuratie" if lang == "nl" else "Open this configuration"}</a>
              </div>
            """)
        items_rows = f"""
          <tr><td colspan="2"><div class="order-items-label">Adapters ({order['quantity']}× PETG)</div>{"".join(item_blocks)}</td></tr>
        """
        if is_unpaid_retry:
            reopen_btn = f'<a class="btn primary" href="{_esc(base)}/?lang={lang}&amp;checkout=1">{"Betaling opnieuw proberen" if lang == "nl" else "Try payment again"}</a>'
        else:
            reopen_btn = f'<a class="btn primary" href="{_esc(base)}/?lang={lang}">{"Nieuwe adapter ontwerpen" if lang == "nl" else "Design another adapter"}</a>'

    status_label = PAID_STATUS_LABELS[lang].get(status)
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#F1F0EB">
  <title>{_esc(order['order_id'])} — {_esc(settings.shop_company_name)}</title>
{chrome.render_font_links(base)}
  <style>{chrome.CHROME_CSS}{ORDER_STYLE}</style>
</head>
<body>
  {chrome.render_site_header(settings=settings, lang=lang, show_language=False)}
  <main class="order-page">
    {f'<p class="order-status">{status_label}</p>' if status_label else ""}
    <h1>{headline}</h1>
    <p class="order-lead">{lead}</p>
    <table class="order-table">
      <tr><th>{"Bestelnummer" if lang == "nl" else "Order ID"}</th><td class="mono">{_esc(order['order_id'])}</td></tr>
      {items_rows}
      {discount_row}
      <tr class="total"><th>{"Totaal" if lang == "nl" else "Total"} ({_esc(domain.vat_note(order["country"], lang))})</th><td class="mono">{_esc(total_str)}</td></tr>
      <tr><th>{"Verzendadres" if lang == "nl" else "Shipping address"}</th><td>{_esc(order['customer_name'])}<br>{'<br>'.join(_esc(line) for line in domain.address_lines(order, lang))}</td></tr>
    </table>
    <div class="order-actions">
      {reopen_btn}
      <a class="btn" href="{_esc(base)}/retour-en-pasgarantie?lang={lang}">{"Retour & pasgarantie" if lang == "nl" else "Returns & fit guarantee"}</a>
      <a class="btn" href="{_esc(base)}/contact?lang={lang}">Contact</a>
    </div>
    <p class="order-note">{_esc(legal['reprint'])}</p>
  </main>
  {chrome.render_site_footer(settings=settings, lang=lang)}
  {poll_script}
  {consent.render_consent_widget(base_prefix=base, lang=lang)}
</body>
</html>"""


def render_admin_dashboard(
    orders: list[dict[str, Any]],
    status_filter: str,
    settings: Settings,
    flash: str = "",
    search_query: str = "",
) -> str:
    base = settings.external_path_prefix
    filters = [
        ("all", "All"),
        ("paid", "Paid"),
        ("printing", "Printing"),
        ("posted", "Posted"),
        ("reprint", "Reprints"),
        ("render_failed", "Render Failed"),
        ("pending_payment", "Pending"),
    ]
    q_suffix = f"&q={_esc(search_query)}" if search_query else ""
    tabs_html = "".join(
        f'<a href="{_esc(base)}/admin?status={f}{q_suffix}" class="{"active" if f == status_filter else ""}">{lbl}</a>'
        for f, lbl in filters
    )

    paid_orders = [o for o in orders if o["status"] in ("paid", "printing", "posted", "reprint")]
    paid_revenue = sum(int(o["total_cents"]) for o in paid_orders)
    to_print = sum(1 for o in orders if o["status"] in ("paid", "printing"))
    total_units = sum(int(o["quantity"]) for o in paid_orders)

    cards_html = []
    for o in orders:
        oid = o["order_id"]
        items = domain.order_items(o)
        item_count = len(items)
        first_cfg = domain.config_from_dict(items[0]["config"])
        parent_tag = f'<span class="badge reprint">Reprint of {_esc(o["parent_order_id"])}</span>' if o.get("parent_order_id") else ""
        render_err = f'<div style="color:var(--danger);font-size:12px;margin-top:6px">Render error: {_esc(o["render_error"])}</div>' if o.get("render_error") else ""
        ip_chip = (
            f'<div style="margin-top:6px"><a class="chip mono" href="{_esc(base)}/admin/activity?days=0&amp;q={_esc(o["client_ip"])}">IP {_esc(o["client_ip"])} →</a></div>'
            if o.get("client_ip")
            else ""
        )

        item_boxes = []
        reprint_item_options = []
        for idx, it in enumerate(items, start=1):
            it_idx = int(it.get("item_index", idx))
            it_cfg = domain.config_from_dict(it["config"])
            top_desc, bottom_desc = domain.describe_ends_bilingual(it_cfg, lang="en")
            it_custom = '<span class="badge pending_payment">Customized</span>' if it.get("customized") else ""
            stem = domain.artifact_stem(oid, it_idx, item_count)
            it_ready = it.get("render_status") == "ready" or o["render_status"] == "ready"
            lbl_suffix = f" #{it_idx}" if item_count > 1 else ""
            files_html = ""
            if it_ready:
                files_html = (
                    f'<a class="btn sm primary" href="{_esc(base)}/admin/orders/{_esc(oid)}/files/{_esc(stem)}.stl">STL{lbl_suffix}</a>'
                    f'<a class="btn sm" href="{_esc(base)}/admin/orders/{_esc(oid)}/files/{_esc(stem)}.scad">SCAD{lbl_suffix}</a>'
                )
            it_cfg_url = it.get("config_url") or o["config_url"]
            item_boxes.append(f"""
              <div class="item-box">
                <div class="item-box-top">
                  <div><strong>{"#" + str(it_idx) + " · " if item_count > 1 else ""}{int(it.get("quantity", 1))}× PETG</strong> · <span class="mono" style="font-size:12.5px">{_esc(it.get("preset_id") or "custom")}</span></div>
                  {it_custom}
                </div>
                <div class="item-meta">
                  <div><strong>Top:</strong> {_esc(top_desc)}</div>
                  <div><strong>Bottom:</strong> {_esc(bottom_desc)}</div>
                  <div>Wall {it_cfg.wall_thickness:.1f} mm · Angle {it_cfg.angle:g}° · Stopper {it_cfg.stopper_side}</div>
                </div>
                <div class="item-files">
                  {files_html}
                  <a class="btn sm" href="{_esc(base)}/{_esc(it_cfg_url)}" target="_blank">Open builder</a>
                </div>
              </div>
            """)
            reprint_item_options.append(
                f'<option value="{it_idx}">Adapter #{it_idx} ({int(it.get("quantity", 1))}× · {it_cfg.bottom_diameter or "?"} mm)</option>'
            )

        reprint_item_select = (
            f'<select name="item_index">{"".join(reprint_item_options)}</select>'
            if item_count > 1
            else ""
        )

        discount = domain.discount_summary(o, "en")
        discount_html = f'<div class="order-date">{_esc(discount[0])}: {_esc(discount[1])}</div>' if discount else ""
        cards_html.append(f"""
          <article class="order-card">
            <div class="order-card-head">
              <div class="order-head-left">
                <span class="order-id">{_esc(oid)}</span>
                <span class="badge {_esc(o['status'])}">{_esc(o['status'])}</span>
                <span class="badge {_esc(o['render_status'])}">STL: {_esc(o['render_status'])}</span>
                {parent_tag}
              </div>
              <div class="order-head-right">
                <div class="order-total">{_esc(domain.format_eur(o['total_cents'], 'en'))} <span style="font-size:12px;font-weight:600;color:var(--muted)">({o['quantity']}×)</span></div>
                {discount_html}
                <div class="order-date">{_esc(_fmt_ts(o['created_at']))} · {_esc(o['language'].upper())}</div>
              </div>
            </div>

            <div class="order-card-body">
              <div>
                <div class="order-section-label">Customer &amp; shipping · {_esc(domain.country_name(o['country'], 'en'))}</div>
                <div class="customer-box">
                  <div><strong>{_esc(o['customer_name'])}</strong></div>
                  <div style="font-size:13px"><a href="mailto:{_esc(o['customer_email'])}">{_esc(o['customer_email'])}</a></div>
                  <div style="margin-top:4px">{'<br>'.join(_esc(line) for line in domain.address_lines(o, 'en'))}</div>
                  {ip_chip}
                  <div style="margin-top:6px"><a class="chip" href="{_esc(base)}/admin/activity?days=0&amp;q={_esc(o['customer_email'])}">View customer activity →</a></div>
                </div>
                {render_err}
              </div>
              <div>
                <div class="order-section-label">Adapter{"" if item_count == 1 else f"s ({item_count} designs · {o['quantity']}× total)"}</div>
                <div class="item-stack">{"".join(item_boxes)}</div>
              </div>
            </div>

            <div class="order-card-foot">
              <div class="actions">
                <a class="btn sm" href="{_esc(base)}/admin/orders/{_esc(oid)}/packing-slip" target="_blank">Packing slip</a>
                <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/status" style="display:inline">
                  <input type="hidden" name="status" value="printing">
                  <button class="btn sm" type="submit">Mark printing</button>
                </form>
                <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/retry-render" style="display:inline">
                  <button class="btn sm" type="submit">Retry STL</button>
                </form>
              </div>
              <form class="post-form" method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/status" onsubmit="return confirm('Mark {_esc(oid)} as POSTED and email the customer?')">
                <input type="hidden" name="status" value="posted">
                <input type="text" name="tracking_code" placeholder="PostNL Track &amp; Trace (optional)" value="{_esc(o.get('tracking_code') or '')}">
                <button class="btn primary" type="submit">Mark posted + email</button>
              </form>
              <details>
                <summary>Create reprint (-R)</summary>
                <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/reprint" style="margin-top:8px;display:grid;gap:8px;max-width:340px">
                  {reprint_item_select}
                  <select name="reprint_type">
                    <option value="reprint_fit_error">Our fit error (€0 — direct queue)</option>
                    <option value="reprint_measurement_error">Wrong measurement (€9.95 + {domain.format_eur(domain.calculate_reprint_pricing('reprint_measurement_error', o['country'])[1], 'en')} Mollie link)</option>
                  </select>
                  <input type="number" step="0.1" name="new_bottom_diameter" placeholder="New bottom Ø mm (optional)" value="{first_cfg.bottom_diameter if first_cfg.bottom_diameter is not None else ''}">
                  <button class="btn" type="submit">Create reprint order</button>
                </form>
              </details>
            </div>
          </article>
        """)

    flash_html = f'<div class="card" style="background:var(--green-tint);border-color:var(--green)">{_esc(flash)}</div>' if flash else ""
    empty_html = '<div class="card" style="color:var(--muted)">No orders match this filter.</div>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#16202a">
  <title>Workshop Admin — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}</style>
</head>
<body>
  {_render_admin_topbar(settings, active="orders")}
  <main>
    {flash_html}
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Shown Orders</div>
        <div class="kpi-val">{len(orders)}</div>
        <div class="kpi-sub">{len(paid_orders)} paid/active</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">To Print / Post</div>
        <div class="kpi-val">{to_print}</div>
        <div class="kpi-sub">paid + printing</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Paid Adapters</div>
        <div class="kpi-val">{total_units}</div>
        <div class="kpi-sub">PETG units</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Paid Revenue</div>
        <div class="kpi-val">{_esc(domain.format_eur(paid_revenue, "en"))}</div>
        <div class="kpi-sub">incl. VAT &amp; post</div>
      </div>
    </div>

    <form class="search-bar" method="get" action="{_esc(base)}/admin">
      <input type="hidden" name="status" value="{_esc(status_filter)}">
      <input type="search" name="q" placeholder="Search order ID, name, email, city, preset, Ø..." value="{_esc(search_query)}">
      <button class="btn primary" type="submit">Search</button>
      {f'<a class="btn" href="{_esc(base)}/admin?status={_esc(status_filter)}">Clear</a>' if search_query else ''}
    </form>

    <nav class="tabs">{tabs_html}</nav>
    <div class="order-list">
      {"".join(cards_html) if cards_html else empty_html}
    </div>
  </main>
</body>
</html>"""


def render_activity_dashboard(
    data: dict[str, Any],
    filters: dict[str, Any],
    settings: Settings,
) -> str:
    base = settings.external_path_prefix
    kpis = data["kpis"]
    groups = data["groups"]
    events = data["events"]
    group_by = filters["group_by"]

    def build_url(**overrides: Any) -> str:
        merged = {**filters, **overrides}
        cleaned = {k: v for k, v in merged.items() if v not in ("", None)}
        return f"{base}/admin/activity?{urlencode(cleaned)}"

    csv_params = {k: v for k, v in filters.items() if k != "group_by" and v not in ("", None)}
    csv_url = f"{base}/admin/activity.csv?{urlencode(csv_params)}"

    group_tabs = [
        ("spec", "Most Requested Adapters"),
        ("diameter", "Popular Diameters"),
        ("preset", "Presets vs Custom"),
        ("visitor", "By Person / IP"),
        ("day", "Daily Trend"),
        ("none", "Raw Event Log"),
    ]
    group_tabs_html = "".join(
        f'<a href="{_esc(build_url(group_by=g))}" class="{"active" if g == group_by else ""}">{lbl}</a>'
        for g, lbl in group_tabs
    )

    day_tabs = [(1, "24h"), (7, "7 days"), (30, "30 days"), (90, "90 days"), (0, "All time")]
    day_tabs_html = "".join(
        f'<a href="{_esc(build_url(days=d))}" class="{"active" if int(filters["days"]) == d else ""}">{lbl}</a>'
        for d, lbl in day_tabs
    )

    def _opt(cur: str, val: str, label: str) -> str:
        sel = ' selected' if str(cur) == str(val) else ''
        return f'<option value="{_esc(val)}"{sel}>{_esc(label)}</option>'

    preset_options = [_opt(filters["preset_id"], "", "All presets"), _opt(filters["preset_id"], "__custom__", "Custom from scratch")]
    for pid in data.get("presets_seen", []):
        preset_options.append(_opt(filters["preset_id"], pid, pid))

    groups_section = ""
    if group_by != "none":
        max_total = max((g["total"] for g in groups), default=1) or 1
        g_cards = []
        for g in groups:
            pct = max(4, int(round(100 * g["total"] / max_total)))
            drill_btn = ""
            if g.get("filter_param"):
                fk, fv = g["filter_param"]
                drill_url = build_url(group_by="none", **{fk: fv})
                drill_btn = f'<a class="btn sm" href="{_esc(drill_url)}">Inspect events</a>'
            open_btn = (
                f'<a class="btn sm" href="{_esc(base)}/{_esc(g["sample_config_url"])}" target="_blank">Open in builder</a>'
                if g.get("sample_config_url")
                else ""
            )
            extra_specs = ""
            if group_by in ("visitor", "diameter", "day") and g.get("top_specs_list"):
                chips = "".join(f'<span class="chip">{_esc(s)}</span>' for s in g["top_specs_list"])
                extra_specs = f'<div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:6px">{chips}</div>'
            g_cards.append(f"""
              <div class="demand-card">
                <div class="demand-top">
                  <div>
                    <div class="demand-title">{_esc(g['label'])}</div>
                    <div class="demand-sub">{_esc(g['subtitle'])} · {g['unique_visitors']} unique · Last: {_esc(_fmt_ts(g['last_seen']))}</div>
                  </div>
                  <div class="mono" style="font-weight:800;font-size:15px;color:var(--slate)">{g['total']} ev</div>
                </div>
                <div class="bar-track"><div class="bar-fill" style="width:{pct}%"></div></div>
                <div class="stat-pills">
                  <span class="stat-pill">Tries: {g['creator_try']}</span>
                  <span class="stat-pill cart">Cart: {g['cart_add']}</span>
                  <span class="stat-pill stl">STL: {g['stl_download']}</span>
                  <span class="stat-pill ord">Orders: {g['order_created']}</span>
                  <span class="stat-pill paid">Paid: {g['order_paid']}</span>
                </div>
                {extra_specs}
                <div class="actions" style="margin-top:8px">
                  {drill_btn}
                  {open_btn}
                </div>
              </div>
            """)
        groups_section = f"""
          <h2 style="font-size:17px;margin:6px 0 10px">Grouped Market Demand ({len(groups)})</h2>
          <div class="group-list" style="margin-bottom:20px">
            {"".join(g_cards) if g_cards else '<div class="card" style="color:var(--muted)">No matching adapter activity yet for these filters.</div>'}
          </div>
        """

    event_labels = {
        "creator_try": "Creator Try",
        "cart_add": "Cart Add",
        "stl_download": "STL Download",
        "order_created": "Order Created",
        "order_paid": "Order Paid",
    }
    ev_limit_show = 150 if group_by == "none" else 30
    ev_cards = []
    for ev in events[:ev_limit_show]:
        et = ev["event_type"]
        who_html = ""
        if ev.get("known_name") or ev.get("known_email"):
            who_str = f"{ev.get('known_name') or ''} ({ev.get('known_email') or ''})".strip()
            who_html = f'<strong>{_esc(who_str)}</strong> · '
        ip_url = build_url(group_by="none", q=ev["ip_address"])
        ref_host = _short_ref(ev.get("referrer"))
        ref_chip = f'<span class="chip">from {_esc(ref_host)}</span>' if ref_host else ""
        order_chip = (
            f'<a class="chip mono" href="{_esc(base)}/admin?q={_esc(ev["order_id"])}">{_esc(ev["order_id"])}</a>'
            if ev.get("order_id")
            else ""
        )
        custom_chip = '<span class="chip">customized</span>' if ev["customized"] else f'<span class="chip">{_esc(ev.get("preset_id") or "custom")}</span>'
        qty_chip = f'<span class="chip mono">{ev["quantity"]}×</span>' if int(ev["quantity"] or 1) > 1 else ""
        ev_cards.append(f"""
          <div class="demand-card">
            <div class="demand-top">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <span class="badge {_esc(et)}">{_esc(event_labels.get(et, et))}</span>
                <span class="mono" style="font-size:12px;color:var(--muted)">{_esc(_fmt_ts(ev['created_at']))}</span>
                {order_chip}
              </div>
              <a class="btn sm" href="{_esc(base)}/{_esc(ev['config_url'])}" target="_blank">Open ↗</a>
            </div>
            <div class="demand-title" style="margin-top:6px">{_esc(ev['spec_signature'])}</div>
            <div class="demand-sub" style="margin-top:4px">
              {who_html}<a class="chip mono" href="{_esc(ip_url)}">IP {_esc(ev['ip_address'])}</a>
              <span class="chip">{_esc(ev['device_type'])} · {_esc(ev['language'].upper())}</span>
              {custom_chip}
              {qty_chip}
              {ref_chip}
            </div>
          </div>
        """)

    events_heading = (
        f"Matching Events ({data['total_matching_events']} total)"
        if group_by == "none"
        else f"Recent Individual Activity (latest {min(ev_limit_show, len(events))} of {data['total_matching_events']})"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#16202a">
  <title>Market Demand &amp; Activity — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}</style>
</head>
<body>
  {_render_admin_topbar(settings, active="activity")}
  <main>
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Creator Tries</div>
        <div class="kpi-val">{kpis['creator_try']}</div>
        <div class="kpi-sub">unique configs tried</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Cart Adds</div>
        <div class="kpi-val">{kpis['cart_add']}</div>
        <div class="kpi-sub">buying intent</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">STL Downloads</div>
        <div class="kpi-val">{kpis['stl_download']}</div>
        <div class="kpi-sub">free 3D prints</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Orders Paid</div>
        <div class="kpi-val">{kpis['order_paid']} <span style="font-size:13px;color:var(--muted)">/ {kpis['order_created']}</span></div>
        <div class="kpi-sub">paid / created</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Unique Visitors</div>
        <div class="kpi-val">{kpis['unique_visitors']}</div>
        <div class="kpi-sub">{kpis['unique_ips']} unique IPs</div>
      </div>
    </div>

    <div class="card">
      <div class="order-section-label">Group By</div>
      <nav class="tabs" style="margin-bottom:10px">{group_tabs_html}</nav>
      <div class="order-section-label">Timeframe</div>
      <nav class="tabs" style="margin-bottom:12px">{day_tabs_html}</nav>

      <form method="get" action="{_esc(base)}/admin/activity">
        <input type="hidden" name="group_by" value="{_esc(group_by)}">
        <input type="hidden" name="days" value="{_esc(filters['days'])}">
        <div class="filter-grid">
          <div class="filter-field">
            <label for="f-event">Event Type</label>
            <select id="f-event" name="event_type">
              {_opt(filters['event_type'], 'all', 'All events')}
              {_opt(filters['event_type'], 'creator_try', 'Creator Try')}
              {_opt(filters['event_type'], 'cart_add', 'Cart Add')}
              {_opt(filters['event_type'], 'stl_download', 'STL Download')}
              {_opt(filters['event_type'], 'order_created', 'Order Created')}
              {_opt(filters['event_type'], 'order_paid', 'Order Paid')}
            </select>
          </div>
          <div class="filter-field">
            <label for="f-top">Top Connector</label>
            <select id="f-top" name="top_style">
              {_opt(filters['top_style'], 'all', 'All connectors')}
              {_opt(filters['top_style'], 'cleantec', 'Festool CLEANTEC D27')}
              {_opt(filters['top_style'], 'dyson', 'Dyson V6')}
              {_opt(filters['top_style'], 'tube', 'Custom Round Tube')}
            </select>
          </div>
          <div class="filter-field">
            <label for="f-custom">Preset vs Custom</label>
            <select id="f-custom" name="custom_filter">
              {_opt(filters['custom_filter'], 'all', 'All')}
              {_opt(filters['custom_filter'], 'custom', 'Custom / modified only')}
              {_opt(filters['custom_filter'], 'preset', 'Unmodified presets only')}
            </select>
          </div>
          <div class="filter-field">
            <label for="f-preset">Starting Preset</label>
            <select id="f-preset" name="preset_id">
              {"".join(preset_options)}
            </select>
          </div>
          <div class="filter-field">
            <label for="f-feat">Special Feature</label>
            <select id="f-feat" name="feature">
              {_opt(filters['feature'], 'all', 'Any feature')}
              {_opt(filters['feature'], 'angled', 'Angled bend (> 0°)')}
              {_opt(filters['feature'], 'stopper', 'Has stopper ridge')}
              {_opt(filters['feature'], 'edge', 'Flush edge alignment')}
            </select>
          </div>
          <div class="filter-field">
            <label for="f-dev">Device</label>
            <select id="f-dev" name="device">
              {_opt(filters['device'], 'all', 'All devices')}
              {_opt(filters['device'], 'mobile', 'Mobile')}
              {_opt(filters['device'], 'desktop', 'Desktop')}
            </select>
          </div>
          <div class="filter-field full">
            <label for="f-q">Search IP, Person, Diameter, Preset, Order</label>
            <input id="f-q" type="search" name="q" placeholder="e.g. 38.0, dyson, 82.161., jeroen..." value="{_esc(filters['q'])}">
          </div>
        </div>
        <div class="actions" style="margin-top:12px">
          <button class="btn primary" type="submit">Apply filters</button>
          <a class="btn" href="{_esc(base)}/admin/activity">Reset</a>
          <a class="btn" href="{_esc(csv_url)}">Export CSV ↓</a>
        </div>
      </form>
    </div>

    {groups_section}

    <h2 style="font-size:17px;margin:6px 0 10px">{_esc(events_heading)}</h2>
    <div class="event-list">
      {"".join(ev_cards) if ev_cards else '<div class="card" style="color:var(--muted)">No events recorded for this filter yet.</div>'}
    </div>
  </main>
</body>
</html>"""


def render_messages_dashboard(
    data: dict[str, Any],
    status_filter: str,
    settings: Settings,
    flash: str = "",
) -> str:
    base = settings.external_path_prefix
    counts = data["counts"]
    messages = data["messages"]
    tabs = [
        ("active", f"All ({counts['total_legit']})"),
        ("new", f"New ({counts['new']})"),
        ("replied", f"Replied ({counts['replied']})"),
        ("archived", "Archived"),
        ("spam", f"Spam Blocked ({counts['spam']})"),
    ]
    tabs_html = "".join(
        f'<a href="{_esc(base)}/admin/messages?status={k}" class="{"active" if status_filter == k else ""}">{lbl}</a>'
        for k, lbl in tabs
    )

    topic_names = {
        "model_request": "Model request",
        "shipping_country": "Intl shipping",
        "payment_question": "Payment",
        "measuring_help": "Measuring help",
        "existing_order": "Order / fit",
        "other": "Other",
    }

    cards = []
    for m in messages:
        mid = m["id"]
        t_lbl = topic_names.get(m["topic"], m["topic"])
        if m["is_spam"]:
            st_badge = f'<span class="badge failed">SPAM: {_esc(m.get("spam_reason") or "blocked")}</span>'
        else:
            b_cls = "paid" if m["status"] == "replied" else ("pending_payment" if m["status"] == "new" else "creator_try")
            st_badge = f'<span class="badge {b_cls}">{_esc(m["status"])}</span>'
        mailto_subj = f"Re: vacuumadapter.com — {t_lbl}"
        mailto_href = f"mailto:{m['email']}?{urlencode({'subject': mailto_subj})}"
        meta_bits = []
        if m.get("country"):
            meta_bits.append(f'<span class="chip">Country: {_esc(m["country"])}</span>')
        if m.get("model_or_order"):
            meta_bits.append(f'<span class="chip">Model/Order: {_esc(m["model_or_order"])}</span>')
        meta_bits.append(f'<a class="chip mono" href="{_esc(base)}/admin/activity?days=0&amp;q={_esc(m["ip_address"])}">IP {_esc(m["ip_address"])}</a>')
        meta_bits.append(f'<span class="chip">{_esc(m["language"].upper())}</span>')

        actions_html = ""
        if not m["is_spam"]:
            actions_html = f"""
              <div class="actions" style="margin-top:10px">
                <a class="btn sm primary" href="{_esc(mailto_href)}">Reply by email ↗</a>
                <form method="post" action="{_esc(base)}/admin/messages/{mid}/status" style="display:inline">
                  <input type="hidden" name="status" value="replied">
                  <button class="btn sm" type="submit">Mark replied</button>
                </form>
                <form method="post" action="{_esc(base)}/admin/messages/{mid}/status" style="display:inline">
                  <input type="hidden" name="status" value="archived">
                  <button class="btn sm" type="submit">Archive</button>
                </form>
              </div>
            """
        cards.append(f"""
          <article class="demand-card">
            <div class="demand-top">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                {st_badge}
                <span class="badge stl_download">{_esc(t_lbl)}</span>
                <span class="mono" style="font-size:12px;color:var(--muted)">{_esc(_fmt_ts(m['created_at']))}</span>
              </div>
              <span class="mono" style="font-size:12px;color:var(--muted)">#{mid}</span>
            </div>
            <div class="demand-title" style="margin-top:6px">{_esc(m['name'])} <span style="font-weight:500;font-size:13.5px;color:var(--muted)">&lt;{_esc(m['email'])}&gt;</span></div>
            <div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:5px">{"".join(meta_bits)}</div>
            <div style="margin-top:10px;padding:10px 12px;border-radius:8px;background:var(--well);border:1px solid var(--line);font-size:14px;white-space:pre-wrap;word-break:break-word">{_esc(m['message'])}</div>
            {actions_html}
          </article>
        """)

    flash_html = f'<div class="card" style="background:var(--green-tint);border-color:var(--green)">{_esc(flash)}</div>' if flash else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#16202a">
  <title>Contact Messages — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}</style>
</head>
<body>
  {_render_admin_topbar(settings, active="messages")}
  <main>
    {flash_html}
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">New Inquiries</div>
        <div class="kpi-val">{counts['new']}</div>
        <div class="kpi-sub">awaiting reply</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Replied</div>
        <div class="kpi-val">{counts['replied']}</div>
        <div class="kpi-sub">handled</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Total Legit</div>
        <div class="kpi-val">{counts['total_legit']}</div>
        <div class="kpi-sub">real messages</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Spam Blocked</div>
        <div class="kpi-val">{counts['spam']}</div>
        <div class="kpi-sub">dropped silently</div>
      </div>
    </div>

    <nav class="tabs">{tabs_html}</nav>
    <div class="event-list">
      {"".join(cards) if cards else '<div class="card" style="color:var(--muted)">No messages in this tab yet.</div>'}
    </div>
  </main>
</body>
</html>"""


def render_security_dashboard(
    data: dict[str, Any],
    filters: dict[str, Any],
    settings: Settings,
    flash: str = "",
) -> str:
    base = settings.external_path_prefix
    kpis = data["kpis"]
    active_blocks = data["active_blocks"]
    attempts = data["attempts"]

    def build_url(**overrides: Any) -> str:
        merged = {**filters, **overrides}
        cleaned = {k: v for k, v in merged.items() if v not in ("", None)}
        return f"{base}/admin/security?{urlencode(cleaned)}"

    outcome_tabs = [("all", "All attempts"), ("failed", "Failed"), ("blocked", "Blocked (429)"), ("success", "Success")]
    outcome_tabs_html = "".join(
        f'<a href="{_esc(build_url(outcome=o))}" class="{"active" if filters["outcome"] == o else ""}">{lbl}</a>'
        for o, lbl in outcome_tabs
    )
    day_tabs = [(1, "24h"), (7, "7 days"), (30, "30 days"), (90, "90 days"), (0, "All time")]
    day_tabs_html = "".join(
        f'<a href="{_esc(build_url(days=d))}" class="{"active" if int(filters["days"]) == d else ""}">{lbl}</a>'
        for d, lbl in day_tabs
    )

    blocks_html = ""
    if active_blocks:
        b_cards = []
        for b in active_blocks:
            b_cards.append(f"""
              <div class="demand-card" style="border-color:#f5c2c0;background:#fff8f7">
                <div class="demand-top">
                  <div>
                    <div class="demand-title mono">{_esc(b['ip_address'])}</div>
                    <div class="demand-sub">
                      {b['failed_count']} failed attempts · Last user: <span class="mono">{_esc(b.get('last_username') or '—')}</span><br>
                      Blocked until <strong>{_esc(_fmt_ts(b['blocked_until']))}</strong>
                    </div>
                  </div>
                  <div class="actions">
                    <a class="btn sm" href="{_esc(build_url(q=b['ip_address'], outcome='all'))}">Filter IP</a>
                    <form method="post" action="{_esc(base)}/admin/security/unblock" style="display:inline">
                      <input type="hidden" name="ip_address" value="{_esc(b['ip_address'])}">
                      <button class="btn sm primary" type="submit">Unblock IP</button>
                    </form>
                  </div>
                </div>
              </div>
            """)
        blocks_html = f"""
          <h2 style="font-size:17px;margin:4px 0 10px;color:var(--danger)">Active 5-Hour IP Lockouts ({len(active_blocks)})</h2>
          <div class="group-list" style="margin-bottom:18px">{"".join(b_cards)}</div>
        """

    attempt_cards = []
    for a in attempts:
        out = a["outcome"]
        ip_filter_url = build_url(q=a["ip_address"], outcome="all")
        act_url = f"{base}/admin/activity?days=0&q={a['ip_address']}"
        lock_note = ""
        if out == "failed" and a.get("locked_until"):
            lock_note = f'<div style="margin-top:6px"><span class="badge failed">Triggered 5h lockout until {_esc(_fmt_ts(a["locked_until"]))}</span></div>'
        elif out == "blocked" and a.get("locked_until"):
            lock_note = f'<div style="margin-top:6px;font-size:12px;color:var(--warn)">Locked until {_esc(_fmt_ts(a["locked_until"]))}</div>'
        ua_short = (a.get("user_agent") or "")[:95]
        attempt_cards.append(f"""
          <div class="demand-card">
            <div class="demand-top">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <span class="badge {_esc(out)}">{_esc(out)}</span>
                <span class="mono" style="font-size:12px;color:var(--muted)">{_esc(_fmt_ts(a['created_at']))}</span>
              </div>
              <a class="chip mono" href="{_esc(ip_filter_url)}">IP {_esc(a['ip_address'])}</a>
            </div>
            <div class="demand-sub" style="margin-top:6px">
              Username: <strong class="mono">{_esc(a.get('username') or '(none)')}</strong>
              · Path: <span class="mono">{_esc(a['path'])}</span>
              · <span class="chip">{_esc(a['device_type'])}</span>
              <a class="chip" href="{_esc(act_url)}">Market activity →</a>
            </div>
            {f'<div style="margin-top:4px;font-size:11.5px;color:var(--muted);word-break:break-word">{_esc(ua_short)}</div>' if ua_short else ''}
            {lock_note}
          </div>
        """)

    flash_html = f'<div class="card" style="background:var(--green-tint);border-color:var(--green)">{_esc(flash)}</div>' if flash else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#16202a">
  <title>Admin Security &amp; Login History — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}</style>
</head>
<body>
  {_render_admin_topbar(settings, active="security")}
  <main>
    {flash_html}
    <div class="card" style="background:var(--well);font-size:13.5px;color:var(--muted)">
      <strong style="color:var(--slate)">Lockout Policy:</strong> Any IP address submitting wrong admin credentials more than <strong>3 times</strong> within 5 hours is automatically blocked for <strong>5 hours</strong> (HTTP 429). Passwords are never stored in logs.
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Active IP Blocks</div>
        <div class="kpi-val" style="color:{"var(--danger)" if kpis["active_blocks"] else "var(--emerald)"}">{kpis['active_blocks']}</div>
        <div class="kpi-sub">currently locked 5h</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Failed Logins</div>
        <div class="kpi-val">{kpis['failed']}</div>
        <div class="kpi-sub">wrong credentials</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Blocked Hits</div>
        <div class="kpi-val">{kpis['blocked']}</div>
        <div class="kpi-sub">rejected while locked</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Successful Logins</div>
        <div class="kpi-val">{kpis['success']}</div>
        <div class="kpi-sub">unique IPs: {kpis['unique_ips']}</div>
      </div>
    </div>

    {blocks_html}

    <div class="card">
      <div class="order-section-label">Outcome</div>
      <nav class="tabs" style="margin-bottom:10px">{outcome_tabs_html}</nav>
      <div class="order-section-label">Timeframe</div>
      <nav class="tabs" style="margin-bottom:12px">{day_tabs_html}</nav>
      <form class="search-bar" style="margin-bottom:0" method="get" action="{_esc(base)}/admin/security">
        <input type="hidden" name="days" value="{_esc(filters['days'])}">
        <input type="hidden" name="outcome" value="{_esc(filters['outcome'])}">
        <input type="search" name="q" placeholder="Filter by IP address, username, or path..." value="{_esc(filters['q'])}">
        <button class="btn primary" type="submit">Filter</button>
        {f'<a class="btn" href="{_esc(base)}/admin/security">Reset</a>' if filters['q'] or filters['outcome'] != 'all' else ''}
      </form>
    </div>

    <h2 style="font-size:17px;margin:6px 0 10px">Login Attempt History ({len(attempts)})</h2>
    <div class="event-list">
      {"".join(attempt_cards) if attempt_cards else '<div class="card" style="color:var(--muted)">No login attempts match this filter.</div>'}
    </div>
  </main>
</body>
</html>"""


def render_models_dashboard(
    models: list[dict[str, Any]],
    all_brands: list[str],
    filters: dict[str, str],
    settings: Settings,
    flash: str = "",
) -> str:
    base = settings.external_path_prefix
    total_count = len(models)
    active_count = sum(1 for m in models if m["active"])
    brand_opts = "".join(
        f'<option value="{_esc(b)}" {"selected" if filters.get("brand", "").lower() == b.lower() else ""}>{_esc(b)}</option>'
        for b in all_brands
    )
    brand_datalist = "".join(f'<option value="{_esc(b)}">' for b in all_brands)

    rows_html = []
    for m in models:
        mid = m["id"]
        is_inner = m["measurement"] == "inner"
        checked = "checked" if m["active"] else ""
        row_style = "" if m["active"] else "opacity:0.65;background:#f8fafc"
        rows_html.append(f"""
          <tr style="{row_style}">
            <td data-label="Brand &amp; Model">
              <form id="edit-model-{mid}" method="post" action="{_esc(base)}/admin/models/{mid}/update"></form>
              <div class="m-stack">
                <input form="edit-model-{mid}" name="brand" value="{_esc(m['brand'])}" list="known-brands" required placeholder="Brand" style="font-weight:600">
                <input form="edit-model-{mid}" name="model_number" value="{_esc(m['model_number'])}" required placeholder="Product no." class="mono">
              </div>
            </td>
            <td data-label="Description (NL / EN)">
              <div class="m-stack">
                <input form="edit-model-{mid}" name="description_nl" value="{_esc(m['description_nl'])}" placeholder="NL omschrijving">
                <input form="edit-model-{mid}" name="description_en" value="{_esc(m['description_en'])}" placeholder="EN description">
              </div>
            </td>
            <td data-label="Diameter &amp; Length">
              <div class="m-pair">
                <input form="edit-model-{mid}" name="diameter_mm" type="number" step="0.1" min="10" max="120" value="{m['diameter_mm']:.1f}" required class="mono" title="Diameter (mm)">
                <input form="edit-model-{mid}" name="length_mm" type="number" step="1" min="15" max="60" value="{m['length_mm']}" required class="mono" title="Length (mm)">
              </div>
            </td>
            <td data-label="Fit Type">
              <select form="edit-model-{mid}" name="measurement">
                <option value="inner" {"selected" if is_inner else ""}>Slides over (inner Ø)</option>
                <option value="outer" {"selected" if not is_inner else ""}>Slides in (outer Ø)</option>
              </select>
            </td>
            <td data-label="Notes &amp; Active">
              <div class="m-stack">
                <input form="edit-model-{mid}" name="notes" value="{_esc(m['notes'])}" placeholder="Spec note">
                <label class="m-check"><input form="edit-model-{mid}" type="checkbox" name="active" value="1" {checked}> Active in shop</label>
              </div>
            </td>
            <td data-label="Actions">
              <div class="m-actions">
                <button form="edit-model-{mid}" class="btn sm primary" type="submit">Save</button>
                <form method="post" action="{_esc(base)}/admin/models/{mid}/delete" onsubmit="return confirm('Delete {_esc(m['brand'])} {_esc(m['model_number'])}?')" style="display:inline">
                  <button class="btn sm" type="submit" style="color:var(--danger);border-color:#f3c4c2">Delete</button>
                </form>
              </div>
            </td>
          </tr>
        """)

    model_extra_css = """
      .model-form-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
      .model-form-grid .span-2 { grid-column: span 2; }
      .model-form-grid label { display: block; font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin-bottom: 4px; }
      .model-form-grid input, .model-form-grid select { width: 100%; min-height: 38px; padding: 6px 9px; border: 1px solid var(--line); border-radius: 7px; font: inherit; font-size: 13.5px; background: #fff; }
      .models-table-wrap { overflow-x: auto; }
      .models-table { width: 100%; border-collapse: collapse; font-size: 13px; }
      .models-table th { text-align: left; font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); padding: 10px 8px; border-bottom: 2px solid var(--line); white-space: nowrap; }
      .models-table td { padding: 9px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
      .models-table input, .models-table select { width: 100%; min-height: 34px; padding: 5px 8px; border: 1px solid var(--line); border-radius: 6px; font: inherit; font-size: 13px; background: #fff; }
      .models-table .m-stack { display: grid; gap: 5px; min-width: 140px; }
      .models-table .m-pair { display: grid; grid-template-columns: 1fr 72px; gap: 5px; min-width: 150px; }
      .models-table .m-check { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--muted); cursor: pointer; }
      .models-table .m-check input { width: auto; min-height: 0; }
      .models-table .m-actions { display: flex; gap: 6px; flex-wrap: nowrap; }
      @media (max-width: 900px) {
        .model-form-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .model-form-grid .span-2 { grid-column: span 2; }
        .models-table thead { display: none; }
        .models-table, .models-table tbody, .models-table tr, .models-table td { display: block; width: 100%; }
        .models-table tr { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; background: #fff; }
        .models-table td { border: 0; padding: 5px 0; }
        .models-table td::before { content: attr(data-label); display: block; font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--muted); margin-bottom: 4px; }
        .models-table .m-stack, .models-table .m-pair { min-width: 0; }
      }
      @media (max-width: 560px) {
        .model-form-grid { grid-template-columns: 1fr; }
        .model-form-grid .span-2 { grid-column: span 1; }
      }
    """

    flash_html = f'<div class="card" style="background:var(--green-tint);border-color:var(--green)">{_esc(flash)}</div>' if flash else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#16202a">
  <title>Brand &amp; Model Catalog — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}{model_extra_css}</style>
</head>
<body>
  {_render_admin_topbar(settings, active="models")}
  <main>
    {flash_html}
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Configured Models</div>
        <div class="kpi-val">{total_count}</div>
        <div class="kpi-sub">matching current filter</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Active in Shop</div>
        <div class="kpi-val">{active_count}</div>
        <div class="kpi-sub">visible in bottom selector</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Brands</div>
        <div class="kpi-val">{len(all_brands)}</div>
        <div class="kpi-sub">distinct manufacturers</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Live Sync</div>
        <div class="kpi-val" style="color:var(--emerald);font-size:18px">Instant</div>
        <div class="kpi-sub">served via /api/models</div>
      </div>
    </div>

    <div class="card">
      <h2 style="font-size:16px;margin:0 0 12px">Add Brand &amp; Model</h2>
      <datalist id="known-brands">{brand_datalist}</datalist>
      <form method="post" action="{_esc(base)}/admin/models/create" class="model-form-grid">
        <div>
          <label for="new-brand">Brand *</label>
          <input id="new-brand" name="brand" list="known-brands" required placeholder="e.g. Makita">
        </div>
        <div>
          <label for="new-model">Product Number / Model *</label>
          <input id="new-model" name="model_number" required placeholder="e.g. SP6000J">
        </div>
        <div>
          <label for="new-diam">Diameter (mm) *</label>
          <input id="new-diam" name="diameter_mm" type="number" step="0.1" min="10" max="120" required placeholder="35.0">
        </div>
        <div>
          <label for="new-fit">Fit Type *</label>
          <select id="new-fit" name="measurement">
            <option value="inner">Slides over port (inner Ø)</option>
            <option value="outer">Slides inside port (outer Ø)</option>
          </select>
        </div>
        <div>
          <label for="new-desc-nl">Description (NL)</label>
          <input id="new-desc-nl" name="description_nl" placeholder="bijv. Invalzaag">
        </div>
        <div>
          <label for="new-desc-en">Description (EN)</label>
          <input id="new-desc-en" name="description_en" placeholder="e.g. Plunge Saw">
        </div>
        <div>
          <label for="new-len">Length (mm)</label>
          <input id="new-len" name="length_mm" type="number" step="1" min="15" max="60" value="28">
        </div>
        <div>
          <label for="new-notes">Notes</label>
          <input id="new-notes" name="notes" placeholder="OEM nozzle / spec note">
        </div>
        <div class="span-2" style="display:flex;align-items:center;gap:12px">
          <button class="btn primary" type="submit">+ Add model</button>
          <span style="font-size:12.5px;color:var(--muted)">Slides over = adapter inner Ø matches tool outer Ø. Slides inside = adapter outer Ø matches port inner Ø.</span>
        </div>
      </form>
    </div>

    <div class="card">
      <form class="search-bar" style="margin-bottom:14px" method="get" action="{_esc(base)}/admin/models">
        <select name="brand" style="min-height:40px;padding:0 10px;border:1px solid var(--line);border-radius:8px;background:#fff;font:inherit">
          <option value="">All brands ({len(all_brands)})</option>
          {brand_opts}
        </select>
        <input type="search" name="q" placeholder="Search brand, product number, description..." value="{_esc(filters.get('q', ''))}">
        <button class="btn primary" type="submit">Filter</button>
        {f'<a class="btn" href="{_esc(base)}/admin/models">Reset</a>' if filters.get('brand') or filters.get('q') else ''}
      </form>

      <div class="models-table-wrap">
        <table class="models-table">
          <thead>
            <tr>
              <th>Brand &amp; Model</th>
              <th>Description (NL / EN)</th>
              <th>Diameter / Length (mm)</th>
              <th>Fit Type</th>
              <th>Notes &amp; Active</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {"".join(rows_html) if rows_html else '<tr><td colspan="6" style="color:var(--muted);padding:16px 8px">No models match this filter.</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
  </main>
</body>
</html>"""


def _discount_rule_text(d: dict[str, Any]) -> str:
    if d["kind"] == "shipping":
        text = "Free shipping"
    elif d["kind"] == "percent":
        text = f"{d['value']}% off"
    else:
        text = f"{domain.format_eur(d['value'], 'en')} off"
    if d["min_subtotal_cents"]:
        text += f" from {domain.format_eur(d['min_subtotal_cents'], 'en')}"
    return text


def _discount_state(d: dict[str, Any]) -> tuple[str, str]:
    """Return (badge class, label) for what a customer would get with this code right now."""
    if not d["active"]:
        return "canceled", "Off"
    if d["expires_on"] and domain.shop_today().isoformat() > d["expires_on"]:
        return "expired", "Expired"
    if d["max_uses"] is not None and d["used_count"] >= d["max_uses"]:
        return "expired", "Used up"
    return "paid", "Active"


def _discount_fields(d: dict[str, Any] | None, prefix: str) -> str:
    """Form fields shared by the create form and every edit form."""
    d = d or {"kind": "amount", "value": 0, "min_subtotal_cents": 0, "max_uses": None, "expires_on": None, "note": ""}

    def euros(cents: int) -> str:
        return f"{cents / 100:.2f}" if cents else ""

    value = str(d["value"]) if d["kind"] == "percent" else euros(d["value"])
    options = "".join(
        f'<option value="{k}"{" selected" if k == d["kind"] else ""}>{label}</option>'
        for k, label in (("amount", "Amount off (€)"), ("percent", "Percentage off (%)"), ("shipping", "Free shipping"))
    )
    return f"""
        <div>
          <label for="{prefix}-kind">Discount type</label>
          <select id="{prefix}-kind" name="kind" data-discount-kind>{options}</select>
        </div>
        <div data-discount-value>
          <label for="{prefix}-value">Discount (€ or %)</label>
          <input id="{prefix}-value" name="value" type="text" inputmode="decimal" value="{_esc(value)}" placeholder="e.g. 5">
        </div>
        <div>
          <label for="{prefix}-min">Minimum order (€)</label>
          <input id="{prefix}-min" name="min_order" type="text" inputmode="decimal" value="{euros(d['min_subtotal_cents'])}" placeholder="No minimum">
        </div>
        <div>
          <label for="{prefix}-uses">Can be used (times)</label>
          <input id="{prefix}-uses" name="max_uses" type="number" min="1" step="1" value="{d['max_uses'] or ''}" placeholder="No limit">
        </div>
        <div>
          <label for="{prefix}-until">Last valid day</label>
          <input id="{prefix}-until" name="expires_on" type="date" value="{_esc(d['expires_on'] or '')}">
        </div>
        <div>
          <label for="{prefix}-note">Note (only you see this)</label>
          <input id="{prefix}-note" name="note" type="text" maxlength="200" value="{_esc(d['note'])}">
        </div>
    """


def render_discounts_dashboard(codes: list[dict[str, Any]], settings: Settings, flash: str = "") -> str:
    base = settings.external_path_prefix
    cards = []
    for d in codes:
        code = _esc(d["code"])
        badge, state = _discount_state(d)
        limit = f"of {d['max_uses']}" if d["max_uses"] is not None else "times, no limit"
        details = [f"Used {d['used_count']} {limit}"]
        if d["held_count"]:
            details.append(f"{d['held_count']} in an open payment")
        details.append(f"valid through {d['expires_on']}" if d["expires_on"] else "no end date")
        if d["note"]:
            details.append(d["note"])
        remove = (
            ""
            if d["order_count"]
            else f"""<form method="post" action="{_esc(base)}/admin/discounts/{code}/delete" onsubmit="return confirm('Delete {code}?')">
              <button class="btn sm" type="submit">Delete</button></form>"""
        )
        orders_link = (
            f'<a class="btn sm" href="{_esc(base)}/admin?status=all&amp;q={code}">View orders</a>' if d["order_count"] else ""
        )
        cards.append(f"""
      <div class="card">
        <div style="display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center">
          <strong class="mono" style="font-size:17px;word-break:break-all">{code}</strong>
          <span class="badge {badge}">{state}</span>
          <span>{_esc(_discount_rule_text(d))}</span>
        </div>
        <div style="font-size:13px;color:var(--muted);margin-top:4px">{_esc(" · ".join(details))}</div>
        <div class="actions" style="margin-top:8px">{orders_link}{remove}</div>
        <details style="margin-top:6px">
          <summary>Edit</summary>
          <form method="post" action="{_esc(base)}/admin/discounts/{code}/update" class="discount-form">
            {_discount_fields(d, f"d-{code}")}
            <div class="full">
              <label class="check"><input type="checkbox" name="active" value="1"{" checked" if d["active"] else ""}> Customers can use this code</label>
              <button class="btn primary" type="submit">Save</button>
            </div>
          </form>
        </details>
      </div>""")

    flash_html = f'<div class="card" role="status" style="background:var(--green-tint);border-color:var(--green)">{_esc(flash)}</div>' if flash else ""
    extra_css = """
      .discount-form { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-top: 8px; }
      .discount-form label { display: block; font-size: 12.5px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }
      .discount-form input:not([type="checkbox"]), .discount-form select {
        width: 100%; min-height: 40px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px;
        font: inherit; background: #fff; color: var(--ink);
      }
      .discount-form .full { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
      .discount-form .check { display: flex; gap: 8px; align-items: center; margin: 0; color: var(--ink); font-size: 14px; }
      @media (max-width: 760px) { .discount-form { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
      @media (max-width: 420px) { .discount-form { grid-template-columns: 1fr; } }
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="theme-color" content="#16202a">
  <title>Discount codes — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}{extra_css}</style>
</head>
<body>
  {_render_admin_topbar(settings, active="discounts")}
  <main>
    {flash_html}
    <div class="card">
      <h2 style="font-size:16px;margin:0 0 4px">New discount code</h2>
      <p style="margin:0;font-size:13px;color:var(--muted)">For a gift code, leave the code empty to get a random one and set "Can be used" to 1. One code works per order. The minimum order counts adapters only, before shipping.</p>
      <form method="post" action="{_esc(base)}/admin/discounts/create" class="discount-form">
        <div class="full" style="display:block">
          <label for="new-code">Code</label>
          <input id="new-code" name="code" type="text" maxlength="32" autocapitalize="characters" autocomplete="off" placeholder="Empty = random code">
        </div>
        {_discount_fields(None, "new")}
        <div class="full"><button class="btn primary" type="submit">Create code</button></div>
      </form>
    </div>
    {"".join(cards) or '<div class="card" style="color:var(--muted)">No discount codes yet.</div>'}
  </main>
  <script>
    document.querySelectorAll("[data-discount-kind]").forEach((sel) => {{
      const box = sel.form.querySelector("[data-discount-value]"), inp = box.querySelector("input");
      const sync = () => {{ const ship = sel.value === "shipping"; box.hidden = ship; inp.disabled = ship; inp.required = !ship; }};
      sel.addEventListener("change", sync);
      sync();
    }});
  </script>
</body>
</html>"""


def render_packing_slip(order: dict[str, Any], settings: Settings) -> str:
    lang = "en" if order.get("language") == "en" else "nl"
    items = domain.order_items(order)
    seller_lines = [settings.shop_company_name, settings.shop_address]
    if settings.shop_kvk:
        seller_lines.append(f"KvK {settings.shop_kvk}")
    if settings.shop_btw_id:
        seller_lines.append(f"BTW {settings.shop_btw_id}")

    discount = domain.discount_summary(order, lang)
    discount_row = (
        f'<tr><th>{_esc(discount[0])}</th><td class="mono">{_esc(discount[1])}</td></tr>' if discount else ""
    )
    item_rows = []
    for idx, it in enumerate(items, start=1):
        it_cfg = domain.config_from_dict(it["config"])
        top_nl, bot_nl = domain.describe_ends_bilingual(it_cfg, lang="nl")
        top_en, bot_en = domain.describe_ends_bilingual(it_cfg, lang="en")
        prefix = f"Adapter #{idx} — " if len(items) > 1 else ""
        item_rows.append(f"""
          <tr><th>{prefix}Startpunt / Preset</th><td class="mono">{_esc(it.get('preset_id') or 'custom')} {"(Aangepast / Customized)" if it.get('customized') else "(Standaard preset)"}</td></tr>
          <tr><th>{prefix}Bovenkant / Top end</th><td>{_esc(top_nl)}<br><span style="color:#555">{_esc(top_en)}</span></td></tr>
          <tr><th>{prefix}Onderkant / Bottom end</th><td>{_esc(bot_nl)}<br><span style="color:#555">{_esc(bot_en)}</span></td></tr>
          <tr><th>{prefix}Details</th><td><strong>{int(it.get('quantity', 1))}× PETG</strong> · Wand {it_cfg.wall_thickness:.1f} mm · Hoek {it_cfg.angle:g}° · Uitlijning {it_cfg.alignment} · Stopper {it_cfg.stopper_side} · Printspeling {it_cfg.print_allowance if it_cfg.optimize else 0:.2f} mm</td></tr>
        """)

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <title>Packing Slip — {_esc(order['order_id'])}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 24px; background: #fff; color: #111; font: 13.5px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    .slip {{ max-width: 680px; margin: 0 auto; border: 1px solid #bbb; padding: 24px; }}
    .top {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #111; padding-bottom: 12px; margin-bottom: 16px; }}
    h1 {{ margin: 0; font: 700 20px/1.15 "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; letter-spacing: -0.02em; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    table {{ width: 100%; border-collapse: collapse; margin: 12px 0; }}
    th, td {{ padding: 7px 6px; border-bottom: 1px solid #ddd; text-align: left; }}
    th {{ width: 34%; color: #444; font-size: 12px; text-transform: uppercase; }}
    .rule {{ margin-top: 14px; padding: 10px 12px; border: 1px solid #ccc; background: #fafafa; font-size: 12.5px; }}
    .no-print {{ margin-bottom: 14px; text-align: right; }}
    @media print {{
      body {{ padding: 0; }}
      .slip {{ border: 0; padding: 0; max-width: 100%; }}
      .no-print {{ display: none !important; }}
    }}
  </style>
</head>
<body>
  <div class="no-print"><button onclick="window.print()" style="padding:8px 14px;cursor:pointer">Print packing slip</button></div>
  <div class="slip">
    <div class="top">
      <div>
        <h1>{_esc(settings.shop_company_name)}</h1>
        <div style="font-size:12px;color:#444">{_esc(" · ".join(seller_lines))}</div>
      </div>
      <div style="text-align:right">
        <div style="font-size:11px;text-transform:uppercase;color:#555">Pakbon / Packing Slip</div>
        <div class="mono" style="font-size:18px;font-weight:700">{_esc(order['order_id'])}</div>
      </div>
    </div>

    <table>
      <tr><th>Verzendadres / Ship to</th><td><strong>{_esc(order['customer_name'])}</strong><br>{'<br>'.join(_esc(line) for line in domain.address_lines(order, 'en'))}</td></tr>
      {"".join(item_rows)}
      {discount_row}
      <tr><th>Totaal / Total</th><td class="mono">{order['quantity']}× PETG · {_esc(domain.format_eur(order['total_cents'], lang))} ({_esc(domain.vat_note(order['country'], lang, order['vat_cents']))})</td></tr>
    </table>

    <div class="rule">
      <strong>Pasgarantie (NL):</strong> {_esc(domain.LEGAL_COPY['nl']['reprint'])}<br><br>
      <strong>Fit guarantee (EN):</strong> {_esc(domain.LEGAL_COPY['en']['reprint'])}
    </div>

    <div style="margin-top:12px;font-size:11.5px;color:#555">
      <div>{_esc(domain.LEGAL_COPY['nl']['safety'])} / {_esc(domain.LEGAL_COPY['en']['safety'])}</div>
      <div style="margin-top:4px">{_esc(domain.LEGAL_COPY['nl']['trademark'])}</div>
      <div style="margin-top:4px">Support: {_esc(settings.shop_support_email)}</div>
    </div>
  </div>
</body>
</html>"""
