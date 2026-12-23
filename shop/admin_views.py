"""Server-rendered HTML views for Order Return Page, /vacuum/admin, and Packing Slip."""

from __future__ import annotations

import html
from typing import Any

from shop import domain
from shop.config import Settings

BASE_STYLE = """
  :root {
    --ink: #131b23; --muted: #526170; --line: #d8e0e8;
    --paper: #f2f5f8; --card: #ffffff; --well: #f7f9fb;
    --slate: #16202a; --green: #1d5fd6; --green-dark: #154ab0; --green-tint: #ebf2fe;
    --emerald: #0f7a52; --emerald-tint: #e8f6f0;
    --warn: #b85d14; --warn-bg: #fdf3e7; --danger: #b42318; --danger-bg: #fef3f2;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--paper); color: var(--ink); font: 15px/1.5 "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
  main { max-width: 1160px; margin: 0 auto; padding: 24px 20px 60px; }
  h1, h2, h3 { margin: 0 0 8px; color: var(--slate); letter-spacing: -0.02em; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 20px; margin-bottom: 16px; }
  .mono { font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace; font-variant-numeric: tabular-nums; }
  .badge { display: inline-block; padding: 4px 8px; border-radius: 5px; font: 600 11.5px/1 "IBM Plex Mono", ui-monospace, Menlo, monospace; text-transform: uppercase; }
  .badge.paid, .badge.ready, .badge.posted { background: var(--emerald-tint); color: var(--emerald); }
  .badge.pending_payment, .badge.queued, .badge.rendering, .badge.printing { background: var(--warn-bg); color: var(--warn); }
  .badge.failed, .badge.canceled, .badge.expired { background: var(--danger-bg); color: var(--danger); }
  .badge.reprint { background: var(--green-tint); color: var(--green-dark); }
  a.btn, button.btn {
    display: inline-block; padding: 8px 12px; border-radius: 7px; border: 1px solid var(--line);
    background: var(--card); color: var(--ink); text-decoration: none; cursor: pointer; font: 600 13px/1.2 inherit;
  }
  a.btn.primary, button.btn.primary { background: var(--green); border-color: var(--green); color: #fff; }
  a.btn:hover, button.btn:hover { border-color: var(--green); }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 11px 9px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; font-size: 13.5px; }
  th { font-size: 12px; font-weight: 700; color: var(--muted); }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }
  .tabs a { padding: 8px 14px; border: 1px solid var(--line); border-radius: 8px; background: var(--card); color: var(--ink); text-decoration: none; font-weight: 600; font-size: 13px; }
  .tabs a.active { background: var(--slate); color: #fff; border-color: var(--slate); }
  .actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  input[type="text"], input[type="number"] { padding: 7px 9px; border: 1px solid var(--line); border-radius: 6px; font: inherit; }
  .topbar { background: var(--slate); color: #f8fafc; border-bottom: 1px solid #243342; }
  .topbar-inner { max-width: 1160px; margin: 0 auto; padding: 14px 20px; display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
  .topbar-brand { display: flex; align-items: center; gap: 10px; text-decoration: none; color: #f8fafc; }
  .topbar-mark { width: 26px; height: 26px; border-radius: 6px; background: var(--green); display: inline-flex; align-items: center; justify-content: center; font: 700 12px/1 "IBM Plex Mono", monospace; }
  .topbar-name { font-weight: 700; font-size: 14px; letter-spacing: -0.01em; }
  .topbar-sub { font-size: 12px; color: #94a3b8; }
  .topbar a.btn { background: transparent; border-color: rgba(255,255,255,0.22); color: #f8fafc; }
  .topbar a.btn:hover { border-color: #fff; background: rgba(255,255,255,0.08); }
  details summary { cursor: pointer; font-weight: 600; font-size: 13px; color: var(--green-dark); }
"""


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def render_order_return_page(order: dict[str, Any], settings: Settings) -> str:
    lang = "en" if order.get("language") == "en" else "nl"
    cfg = domain.config_from_dict(order["config"])
    top_desc, bottom_desc = domain.describe_ends_bilingual(cfg, lang=lang)
    legal = domain.LEGAL_COPY[lang]
    status = order["status"]
    total_str = domain.format_eur(order["total_cents"], lang)
    base = settings.external_path_prefix

    if status in ("paid", "printing", "posted"):
        headline = "Betaling ontvangen — bedankt!" if lang == "nl" else "Payment received — thank you!"
        lead = (
            f"We hebben uw bestelling ontvangen en een bevestiging gestuurd naar {_esc(order['customer_email'])}. {legal['lead_time']}"
            if lang == "nl"
            else f"We received your order and sent a confirmation to {_esc(order['customer_email'])}. {legal['lead_time']}"
        )
        poll_script = ""
    elif status == "pending_payment":
        headline = "Betaling wordt bevestigd..." if lang == "nl" else "Confirming your payment..."
        lead = (
            "Een ogenblik geduld terwijl we de status bij uw bank controleren."
            if lang == "nl"
            else "One moment while we confirm the payment with your bank."
        )
        poll_script = f"""<script>
          setTimeout(() => location.reload(), 2500);
        </script>"""
    else:
        headline = "Betaling niet voltooid" if lang == "nl" else "Payment not completed"
        lead = (
            "Uw betaling is geannuleerd, verlopen of mislukt. U kunt uw configuratie opnieuw openen en het opnieuw proberen."
            if lang == "nl"
            else "Your payment was canceled, expired, or failed. You can reopen your configuration and try again."
        )
        poll_script = ""

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#16202a">
  <title>{_esc(order['order_id'])} — {_esc(settings.shop_company_name)}</title>
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-PLHG9L2K"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>{BASE_STYLE}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner" style="max-width:740px">
      <a class="topbar-brand" href="{_esc(base)}/">
        <span class="topbar-mark">MC</span>
        <span>
          <span class="topbar-name">{_esc(settings.shop_company_name)}</span>
          <span class="topbar-sub"> · {"Bestelstatus" if lang == "nl" else "Order status"}</span>
        </span>
      </a>
      <a class="btn" href="{_esc(base)}/">← {"Configurator" if lang == "nl" else "Configurator"}</a>
    </div>
  </header>
  <main style="max-width:740px">
    <div class="card">
      <span class="badge {_esc(status)}">{_esc(status)}</span>
      <h1 style="margin-top:8px">{headline}</h1>
      <p style="color:var(--muted)">{lead}</p>
      <table>
        <tr><th>{"Bestelnummer" if lang == "nl" else "Order ID"}</th><td class="mono"><strong>{_esc(order['order_id'])}</strong></td></tr>
        <tr><th>{"Bovenkant" if lang == "nl" else "Top end"}</th><td>{_esc(top_desc)}</td></tr>
        <tr><th>{"Onderkant" if lang == "nl" else "Bottom end"}</th><td>{_esc(bottom_desc)}</td></tr>
        <tr><th>{"Aantal & materiaal" if lang == "nl" else "Quantity & material"}</th><td>{order['quantity']}× PETG</td></tr>
        <tr><th>{"Totaal (incl. 21% btw)" if lang == "nl" else "Total (incl. 21% VAT)"}</th><td class="mono"><strong>{_esc(total_str)}</strong></td></tr>
        <tr><th>{"Verzendadres" if lang == "nl" else "Shipping address"}</th><td>{_esc(order['customer_name'])}<br>{_esc(order['street'])} {_esc(order['house_number'])}<br>{_esc(order['postal_code'])} {_esc(order['city'])}</td></tr>
      </table>
      <div class="actions" style="margin-top:16px">
        <a class="btn primary" href="{_esc(base)}/{_esc(order['config_url'])}">{"Open configuratie" if lang == "nl" else "Reopen configuration"}</a>
        <a class="btn" href="{_esc(base)}/retour-en-pasgarantie?lang={lang}">{"Retour & pasgarantie" if lang == "nl" else "Returns & fit guarantee"}</a>
        <a class="btn" href="{_esc(base)}/contact?lang={lang}">Contact</a>
      </div>
      <p style="font-size:12.5px;color:var(--muted);margin-top:16px">
        {_esc(legal['reprint'])}<br>
        {"Vragen? Mail naar" if lang == "nl" else "Questions? Email"} <a href="mailto:{_esc(settings.shop_support_email)}">{_esc(settings.shop_support_email)}</a>
        · {_esc(settings.shop_company_name)} ({_esc(settings.shop_owner_name)}), {_esc(settings.shop_address)}
        · KvK {_esc(settings.shop_kvk)} · Btw-id {_esc(settings.shop_btw_id)}<br>
        {_esc(legal['trademark'])}
      </p>
    </div>
  </main>
  {poll_script}
</body>
</html>"""


def render_admin_dashboard(
    orders: list[dict[str, Any]],
    status_filter: str,
    settings: Settings,
    flash: str = "",
) -> str:
    base = settings.external_path_prefix
    filters = [
        ("all", "All"),
        ("paid", "Paid"),
        ("printing", "Printing"),
        ("posted", "Posted"),
        ("reprint", "Reprints"),
        ("render_failed", "Render Failed"),
        ("pending_payment", "Pending Payment"),
    ]
    tabs_html = "".join(
        f'<a href="{_esc(base)}/admin?status={f}" class="{"active" if f == status_filter else ""}">{lbl}</a>'
        for f, lbl in filters
    )

    rows_html = []
    for o in orders:
        oid = o["order_id"]
        cfg = domain.config_from_dict(o["config"])
        top_desc, bottom_desc = domain.describe_ends_bilingual(cfg, lang="en")
        custom_tag = ' <span class="badge pending_payment">Customized</span>' if o["customized"] else ""
        parent_tag = f' <span class="badge reprint">Reprint of {_esc(o["parent_order_id"])}</span>' if o.get("parent_order_id") else ""
        render_err = f'<div style="color:var(--danger);font-size:12px;margin-top:4px">{_esc(o["render_error"])}</div>' if o.get("render_error") else ""

        file_links = ""
        if o["render_status"] == "ready":
            file_links = (
                f'<a class="btn primary" href="{_esc(base)}/admin/orders/{_esc(oid)}/files/{_esc(oid)}.stl">STL</a>'
                f'<a class="btn" href="{_esc(base)}/admin/orders/{_esc(oid)}/files/{_esc(oid)}.scad">SCAD</a>'
            )

        rows_html.append(f"""
          <tr>
            <td>
              <div class="mono"><strong>{_esc(oid)}</strong></div>
              <div style="margin-top:4px"><span class="badge {_esc(o['status'])}">{_esc(o['status'])}</span>{parent_tag}</div>
              <div style="font-size:12px;color:var(--muted);margin-top:4px">{_esc(o['created_at'])} · {_esc(o['language'].upper())}</div>
            </td>
            <td>
              <div><strong>{_esc(o['customer_name'])}</strong></div>
              <div style="font-size:12.5px;color:var(--muted)">{_esc(o['customer_email'])}</div>
              <div style="font-size:12.5px">{_esc(o['street'])} {_esc(o['house_number'])}, {_esc(o['postal_code'])} {_esc(o['city'])}</div>
            </td>
            <td>
              <div>Preset: <span class="mono">{_esc(o.get('preset_id') or 'custom')}</span>{custom_tag}</div>
              <div style="font-size:12.5px">Top: {_esc(top_desc)}</div>
              <div style="font-size:12.5px">Bottom: {_esc(bottom_desc)}</div>
              <div style="font-size:12px;color:var(--muted)">Wall {cfg.wall_thickness:.1f} mm · Angle {cfg.angle:g}° · Stopper {cfg.stopper_side} · Qty {o['quantity']} · <span class="mono">{_esc(domain.format_eur(o['total_cents'], 'en'))}</span></div>
            </td>
            <td>
              <span class="badge {_esc(o['render_status'])}">{_esc(o['render_status'])}</span>
              <div style="font-size:12px;color:var(--muted)">Attempts: {o['render_attempts']}</div>
              {render_err}
            </td>
            <td>
              <div class="actions">
                {file_links}
                <a class="btn" href="{_esc(base)}/{_esc(o['config_url'])}" target="_blank">Open configurator</a>
                <a class="btn" href="{_esc(base)}/admin/orders/{_esc(oid)}/packing-slip" target="_blank">Packing slip</a>
                <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/retry-render" style="display:inline">
                  <button class="btn" type="submit">Retry render</button>
                </form>
                <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/status" style="display:inline">
                  <input type="hidden" name="status" value="printing">
                  <button class="btn" type="submit">Mark printing</button>
                </form>
              </div>
              <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/status" style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap" onsubmit="return confirm('Mark {_esc(oid)} as POSTED and email the customer?')">
                <input type="hidden" name="status" value="posted">
                <input type="text" name="tracking_code" placeholder="Track &amp; trace (optional)" value="{_esc(o.get('tracking_code') or '')}" style="width:170px">
                <button class="btn primary" type="submit">Mark posted + email</button>
              </form>
              <details style="margin-top:8px">
                <summary>Create reprint (-R)</summary>
                <form method="post" action="{_esc(base)}/admin/orders/{_esc(oid)}/reprint" style="margin-top:6px;display:grid;gap:6px;max-width:280px">
                  <select name="reprint_type" style="padding:6px">
                    <option value="reprint_fit_error">Our fit error (€0 — direct queue)</option>
                    <option value="reprint_measurement_error">Wrong measurement (€9.95 + €6.95 Mollie link)</option>
                  </select>
                  <input type="number" step="0.1" name="new_bottom_diameter" placeholder="New bottom Ø mm (optional)" value="{cfg.bottom_diameter if cfg.bottom_diameter is not None else ''}">
                  <button class="btn" type="submit">Create reprint order</button>
                </form>
              </details>
            </td>
          </tr>
        """)

    flash_html = f'<div class="card" style="background:var(--green-tint);border-color:var(--green)">{_esc(flash)}</div>' if flash else ""
    empty_html = '<tr><td colspan="5" style="color:var(--muted)">No orders match this filter.</td></tr>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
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
  <header class="topbar">
    <div class="topbar-inner">
      <div class="topbar-brand">
        <span class="topbar-mark">MC</span>
        <div>
          <div class="topbar-name">Workshop Admin — {_esc(settings.shop_company_name)}</div>
          <div class="topbar-sub">Production STL/SCAD files, packing slips, status transitions &amp; reprints</div>
        </div>
      </div>
      <a class="btn" href="{_esc(base)}/">← Back to configurator</a>
    </div>
  </header>
  <main>
    {flash_html}
    <nav class="tabs">{tabs_html}</nav>
    <div class="card" style="overflow-x:auto">
      <table>
        <thead>
          <tr><th>Order</th><th>Customer &amp; NL Address</th><th>Configuration</th><th>Render</th><th>Workshop Actions</th></tr>
        </thead>
        <tbody>
          {"".join(rows_html) if rows_html else empty_html}
        </tbody>
      </table>
    </div>
  </main>
</body>
</html>"""


def render_packing_slip(order: dict[str, Any], settings: Settings) -> str:
    lang = "en" if order.get("language") == "en" else "nl"
    cfg = domain.config_from_dict(order["config"])
    top_nl, bot_nl = domain.describe_ends_bilingual(cfg, lang="nl")
    top_en, bot_en = domain.describe_ends_bilingual(cfg, lang="en")
    seller_lines = [settings.shop_company_name, settings.shop_address]
    if settings.shop_kvk:
        seller_lines.append(f"KvK {settings.shop_kvk}")
    if settings.shop_btw_id:
        seller_lines.append(f"BTW {settings.shop_btw_id}")

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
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
      <tr><th>Verzendadres / Ship to</th><td><strong>{_esc(order['customer_name'])}</strong><br>{_esc(order['street'])} {_esc(order['house_number'])}<br>{_esc(order['postal_code'])} {_esc(order['city'])}, Nederland</td></tr>
      <tr><th>Startpunt / Preset</th><td class="mono">{_esc(order.get('preset_id') or 'custom')} {"(Aangepast / Customized)" if order['customized'] else "(Standaard preset)"}</td></tr>
      <tr><th>Bovenkant / Top end</th><td>{_esc(top_nl)}<br><span style="color:#555">{_esc(top_en)}</span></td></tr>
      <tr><th>Onderkant / Bottom end</th><td>{_esc(bot_nl)}<br><span style="color:#555">{_esc(bot_en)}</span></td></tr>
      <tr><th>Details</th><td>PETG · {order['quantity']}× · Wand {cfg.wall_thickness:.1f} mm · Hoek {cfg.angle:g}° · Uitlijning {cfg.alignment} · Stopper {cfg.stopper_side} · Printspeling {cfg.print_allowance if cfg.optimize else 0:.2f} mm</td></tr>
      <tr><th>Totaal / Total</th><td class="mono">{_esc(domain.format_eur(order['total_cents'], lang))} (incl. 21% BTW: {_esc(domain.format_eur(order['vat_cents'], lang))})</td></tr>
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
