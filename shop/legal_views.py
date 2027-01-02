"""Server-rendered bilingual (NL/EN) legal, contact, returns, and privacy pages."""

from __future__ import annotations

import html
import json
from typing import Any

from shop import chrome, consent, domain
from shop.config import Settings, page_lang

LEGAL_STYLE = """
  :root {
    --ink: #1C1F1D; --muted: #5A5E58; --line: #7F8179;
    --paper: #F1F0EB; --card: #FBFAF7; --well: #E5E6E1;
    --slate: #1C1F1D; --cobalt: #1C1F1D; --cobalt-dark: #B23A00; --cobalt-wash: #FFD9C4;
    --emerald: #23613A; --emerald-wash: #E5E6E1;
    --amber: #B23A00; --amber-wash: #FFD9C4;
  }
  .card, .doc-nav a, .callout, .summary-tile, .contact-form, .cf-field input, .cf-field select, .cf-field textarea, .cf-submit { border-radius: 0 !important; }
  .card { border: 1.5px solid #1C1F1D !important; }
  .card h1, .card h2 { font-family: 'Barlow Semi Condensed', 'Barlow', system-ui, sans-serif !important; }
  .cf-submit { background: #FF6314 !important; color: #1C1F1D !important; border: 1.5px solid #1C1F1D !important; }
  .cf-submit:hover { background: #ff7935 !important; }
  .doc-nav a.active { background: #1C1F1D !important; border-color: #1C1F1D !important; color: #F1F0EB !important; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 15.5px/1.6 "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--cobalt); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .topbar {
    background: var(--slate);
    color: #f8fafc;
    border-bottom: 1px solid #243342;
  }
  .topbar-inner {
    max-width: 920px;
    margin: 0 auto;
    padding: 15px 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    color: #f8fafc;
    text-decoration: none;
  }
  .brand:hover { text-decoration: none; }
  .brand-mark {
    width: 28px;
    height: 28px;
    border-radius: 7px;
    background: var(--cobalt);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font: 700 12px/1 "IBM Plex Mono", monospace;
    color: #fff;
  }
  .brand-name { font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }
  .brand-sub { font-size: 12.5px; color: #94a3b8; }
  .top-actions { display: flex; align-items: center; gap: 10px; }
  .back-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 13px;
    border-radius: 7px;
    border: 1px solid rgba(255,255,255,0.22);
    color: #f8fafc;
    font-weight: 600;
    font-size: 13px;
    text-decoration: none;
  }
  .back-btn:hover { background: rgba(255,255,255,0.08); text-decoration: none; }
  .lang-links {
    display: inline-flex;
    border: 1px solid rgba(255,255,255,0.22);
    border-radius: 7px;
    overflow: hidden;
  }
  .lang-links a {
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 700;
    color: #cbd5e1;
    text-decoration: none;
  }
  .lang-links a.active { background: var(--cobalt); color: #fff; }
  main {
    max-width: 920px;
    margin: 0 auto;
    padding: 28px 20px 64px;
  }
  .doc-nav {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 18px;
  }
  .doc-nav a {
    padding: 8px 13px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: var(--card);
    color: var(--ink);
    font-size: 13.5px;
    font-weight: 600;
    text-decoration: none;
  }
  .doc-nav a:hover { border-color: var(--cobalt); text-decoration: none; }
  .doc-nav a.active { background: var(--slate); border-color: var(--slate); color: #fff; }
  .card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 26px 28px;
    margin-bottom: 18px;
  }
  h1 { margin: 0 0 8px; font-size: 26px; line-height: 1.2; color: var(--slate); letter-spacing: -0.02em; }
  h2 { margin: 24px 0 8px; font-size: 17px; color: var(--slate); letter-spacing: -0.01em; }
  h2:first-of-type { margin-top: 16px; }
  p { margin: 0 0 12px; color: var(--ink); }
  ul, ol { margin: 0 0 14px; padding-left: 20px; }
  li + li { margin-top: 5px; }
  .lead { font-size: 16px; color: var(--muted); margin-bottom: 18px; }
  .mono { font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace; font-variant-numeric: tabular-nums; }
  .callout {
    padding: 14px 16px;
    border-radius: 9px;
    border-left: 3px solid var(--cobalt);
    background: var(--cobalt-wash);
    margin: 14px 0 18px;
    font-size: 14.5px;
  }
  .callout.emerald { border-left-color: var(--emerald); background: var(--emerald-wash); }
  .callout.amber { border-left-color: var(--amber); background: var(--amber-wash); color: #7a3c09; }
  .kv-table { width: 100%; border-collapse: collapse; margin: 10px 0 16px; }
  .kv-table th, .kv-table td {
    padding: 10px 12px;
    border-bottom: 1px solid var(--line);
    text-align: left;
    vertical-align: top;
    font-size: 14.5px;
  }
  .kv-table th { width: 32%; color: var(--muted); font-weight: 600; }
  .summary-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
    margin: 16px 0 20px;
  }
  .summary-tile {
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 14px 16px;
    background: var(--well);
  }
  .summary-tile strong { display: block; font-size: 14.5px; color: var(--slate); margin-bottom: 4px; }
  .summary-tile .tag {
    display: inline-block;
    font: 700 12px/1 "IBM Plex Mono", monospace;
    padding: 4px 7px;
    border-radius: 5px;
    margin-bottom: 8px;
  }
  .tag.free { background: var(--emerald-wash); color: var(--emerald); }
  .tag.reprint { background: var(--cobalt-wash); color: var(--cobalt-dark); }
  .tag.custom { background: var(--amber-wash); color: var(--amber); }
  .footer-meta {
    margin-top: 24px;
    font-size: 13px;
    color: var(--muted);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }
  .contact-form {
    margin: 18px 0 24px;
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: var(--well);
  }
  .cf-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .cf-field { margin-bottom: 12px; }
  .cf-field label {
    display: block;
    font-size: 13px;
    font-weight: 700;
    color: var(--slate);
    margin-bottom: 5px;
  }
  .cf-field input, .cf-field select, .cf-field textarea {
    width: 100%;
    padding: 10px 12px;
    border: 1px solid #bcc8d4;
    border-radius: 8px;
    background: #fff;
    color: var(--ink);
    font: inherit;
    font-size: 14.5px;
  }
  .cf-field textarea { min-height: 120px; resize: vertical; line-height: 1.5; }
  .cf-field input:focus, .cf-field select:focus, .cf-field textarea:focus {
    outline: 2px solid var(--cobalt);
    border-color: var(--cobalt);
  }
  .cf-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 46px;
    padding: 10px 20px;
    border: 0;
    border-radius: 9px;
    background: var(--cobalt);
    color: #fff;
    font: 700 15px/1.2 inherit;
    cursor: pointer;
  }
  .cf-btn:hover:enabled { background: var(--cobalt-dark); }
  .cf-btn:disabled { background: #94a3b8; cursor: not-allowed; }
  .cf-hp {
    position: absolute;
    left: -9999px;
    width: 1px;
    height: 1px;
    opacity: 0;
    pointer-events: none;
  }
  .cf-alert {
    margin-top: 12px;
    padding: 12px 14px;
    border-radius: 8px;
    font-size: 14px;
    font-weight: 600;
  }
  .cf-alert.ok { background: var(--emerald-wash); border-left: 3px solid var(--emerald); color: #0e4f36; }
  .cf-alert.err { background: #fef3f2; border-left: 3px solid #b42318; color: #912018; }
  .cf-alert[hidden] { display: none; }
  @media (max-width: 720px) {
    .card { padding: 20px 16px; }
    .contact-form { padding: 16px 14px; }
    .summary-grid, .cf-grid { grid-template-columns: 1fr; }
    .cf-btn { width: 100%; }
    .kv-table th { width: 40%; }
  }
"""


def _vat_terms(lang: str) -> str:
    """Which VAT and duties the prices include, for the countries that are open."""
    en, countries = lang == "en", domain.open_countries()
    parts = [
        "Our prices are the same for every country and include 21% Dutch VAT (btw) for EU orders."
        if en
        else "Onze prijzen zijn voor elk land gelijk, inclusief 21% btw voor bestellingen binnen de EU."
    ]
    if "GB" in countries:
        parts.append(
            "For orders to the United Kingdom they include 20% UK VAT."
            if en
            else "Voor bestellingen naar het Verenigd Koninkrijk zijn ze inclusief 20% Britse btw."
        )
    if "US" in countries:
        parts.append(
            "For orders to the United States we charge no VAT and the price includes US import duties."
            if en
            else "Voor bestellingen naar de Verenigde Staten rekenen wij geen btw en zijn de Amerikaanse invoerrechten inbegrepen."
        )
    return " ".join(parts)


def _excluded_areas(lang: str) -> str:
    """Areas of the open countries where we do not deliver; their postcodes are refused at checkout."""
    en, countries = lang == "en", domain.open_countries()
    areas = []
    if "GB" in countries:
        areas.append("Northern Ireland and the Channel Islands" if en else "Noord-Ierland en de Kanaaleilanden")
    if countries.keys() & {"DE", "DK", "ES", "FI", "FR", "GR", "IT"}:
        areas.append(
            "parts of EU countries outside the EU VAT area, such as the Canary Islands, Ceuta, Melilla, Greenland, Åland, and the French overseas territories"
            if en
            else "delen van EU-landen buiten het btw-gebied van de EU, zoals de Canarische Eilanden, Ceuta, Melilla, Groenland, Åland en de Franse overzeese gebieden"
        )
    if not areas:
        return ""
    return f" We cannot deliver to {', or to '.join(areas)}." if en else f" Wij leveren niet in {', en niet in '.join(areas)}."


def _shipping_rates_html(lang: str) -> str:
    """One list item per rate, with the countries that share it."""
    groups: dict[tuple[int, int | None], list[str]] = {}
    for code, rate in domain.open_countries().items():
        groups.setdefault((rate["shipping_cents"], rate["free_from_cents"]), []).append(domain.country_name(code, lang))
    items = []
    for (cents, free_from_cents), names in groups.items():
        free = ""
        if free_from_cents is not None:
            free_from = domain.format_eur(free_from_cents, lang)
            free = f", {'free from' if lang == 'en' else 'gratis vanaf'} <strong>{free_from}</strong>"
        cost = domain.format_eur(cents, lang)
        items.append(f"<li>{_esc(domain.join_names(names, lang))}: <strong>{cost}</strong>{free}</li>")
    return "".join(items)


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _render_shell(
    *,
    settings: Settings,
    lang: str,
    active_slug: str,
    title: str,
    body_html: str,
) -> str:
    base = settings.external_path_prefix
    nav_items = [
        ("blog", "/blog", "Kennisbank & Blog", "Blog & Guides"),
        ("contact", "/contact", "Contact", "Contact"),
        ("voorwaarden", "/voorwaarden", "Algemene voorwaarden", "Terms & conditions"),
        ("retour", "/retour-en-pasgarantie", "Retour & pasgarantie", "Returns & fit guarantee"),
        ("privacy", "/privacy", "Privacyverklaring", "Privacy policy"),
    ]
    current_path = dict((slug, path) for slug, path, _, _ in nav_items)[active_slug]
    nav_html = "".join(
        f'<a href="{_esc(base)}{path}?lang={lang}" class="{"active" if slug == active_slug else ""}">'
        f'{_esc(nl_lbl if lang == "nl" else en_lbl)}</a>'
        for slug, path, nl_lbl, en_lbl in nav_items
    )
    back_label = "Terug naar configurator" if lang == "nl" else "Back to configurator"
    sub_label = "Stofzuigeradapters op maat" if lang == "nl" else "Custom vacuum hose adapters"
    seller_foot = (
        f"{settings.shop_company_name} ({settings.shop_owner_name}) · {settings.shop_address}"
        f" · KvK {settings.shop_kvk} · Btw-id {settings.shop_btw_id}"
    )
    meta_descriptions = {
        ("contact", "nl"): f"Contact- en bedrijfsgegevens van {settings.shop_company_name} (vacuumadapter.com) in Den Haag. KvK {settings.shop_kvk}, e-mail {settings.shop_support_email}.",
        ("contact", "en"): f"Contact and seller registration details for {settings.shop_company_name} (vacuumadapter.com) in The Hague, NL. KvK {settings.shop_kvk}, email {settings.shop_support_email}.",
        ("voorwaarden", "nl"): "Algemene voorwaarden van vacuumadapter.com (MeloenCreations) voor op maat gemaakte PETG-stofzuigeradapters, levering via PostNL en 30 dagen pasgarantie.",
        ("voorwaarden", "en"): "Terms and conditions of vacuumadapter.com (MeloenCreations) for custom-made PETG vacuum hose adapters, PostNL delivery, and 30-day fit guarantee.",
        ("retour", "nl"): "Retourbeleid en 30 dagen pasgarantie van vacuumadapter.com: gratis herdruk bij onze maatfout, voordelige herdruk bij een eigen meetfout.",
        ("retour", "en"): "Returns and 30-day fit guarantee at vacuumadapter.com: free reprint on our fit error, subsidized €9.95 reprint if you mis-measured.",
        ("privacy", "nl"): "Privacyverklaring (AVG) van vacuumadapter.com (MeloenCreations): hoe wij omgaan met verzendgegevens, bestellingen en configuratorgebruik.",
        ("privacy", "en"): "GDPR privacy policy of vacuumadapter.com (MeloenCreations): how we process shipping details, orders, and configurator usage.",
    }
    meta_desc = meta_descriptions.get((active_slug, lang), f"{title} — vacuumadapter.com")
    nl_url = settings.absolute_url(f"{current_path}?lang=nl")
    en_url = settings.absolute_url(f"{current_path}?lang=en")
    canonical_url = en_url if lang == "en" else nl_url
    og_image = settings.absolute_url("/static/blog/vacuum-hose-sizes.jpg")
    page_type = "ContactPage" if active_slug == "contact" else "WebPage"
    ld = {
        "@context": "https://schema.org",
        "@type": page_type,
        "name": title,
        "description": meta_desc,
        "url": canonical_url,
        "inLanguage": lang,
        "isPartOf": {"@type": "WebSite", "name": "vacuumadapter.com", "url": settings.absolute_url("/")},
    }
    safe_ld = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#F1F0EB">
  <title>{_esc(title)} — vacuumadapter.com</title>
  <meta name="description" content="{_esc(meta_desc)}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <link rel="canonical" href="{_esc(canonical_url)}">
  <link rel="alternate" hreflang="nl" href="{_esc(nl_url)}">
  <link rel="alternate" hreflang="en" href="{_esc(en_url)}">
  <link rel="alternate" hreflang="x-default" href="{_esc(en_url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="vacuumadapter.com">
  <meta property="og:title" content="{_esc(title)} — vacuumadapter.com">
  <meta property="og:description" content="{_esc(meta_desc)}">
  <meta property="og:url" content="{_esc(canonical_url)}">
  <meta property="og:image" content="{_esc(og_image)}">
  <meta property="og:locale" content="{"en_US" if lang == "en" else "nl_NL"}">
  <meta name="twitter:card" content="summary_large_image">
  <script type="application/ld+json">{safe_ld}</script>
{chrome.render_font_links(base)}
  <style>{chrome.CHROME_CSS}{LEGAL_STYLE}</style>
</head>
<body>
  {chrome.render_site_header(
      settings=settings,
      lang=lang,
      active="contact" if active_slug == "contact" else "",
      page_path=current_path,
  )}
  <main>
    <nav class="doc-nav" aria-label="Shop info">{nav_html}</nav>
    <article class="card">
      {body_html}
    </article>
  </main>
  {chrome.render_site_footer(settings=settings, lang=lang)}
  {consent.render_consent_widget(base_prefix=base, lang=lang)}
</body>
</html>"""


def render_contact_page(settings: Settings, raw_lang: str | None = "en") -> str:
    lang = page_lang(raw_lang)
    base = settings.external_path_prefix
    email = _esc(settings.shop_support_email)
    company = _esc(settings.shop_company_name)
    owner = _esc(settings.shop_owner_name)
    address = _esc(settings.shop_address)
    kvk = _esc(settings.shop_kvk)
    btw = _esc(settings.shop_btw_id)
    form_token = _esc(settings.make_contact_token())

    if lang == "en":
        topics = [
            ("model_request", "Request a specific vacuum or power-tool model"),
            ("shipping_country", "Shipping to a country not listed at checkout"),
            ("payment_question", "Payment, iDEAL, or invoice question"),
            ("measuring_help", "Help measuring a hose or tapered port"),
            ("existing_order", "Question about an existing order / fit guarantee"),
            ("other", "Other question"),
        ]
        topic_opts = "".join(f'<option value="{v}">{_esc(lbl)}</option>' for v, lbl in topics)
        contact_form = f"""
        <form class="contact-form" id="contact-form" novalidate>
          <h2 style="margin-top:0">Send us a message</h2>
          <p style="font-size:14px;color:var(--muted);margin-bottom:14px">Ask about a missing vacuum/tool preset, shipping outside the EU, payment options, or sizing advice.</p>
          <input type="hidden" name="form_token" value="{form_token}">
          <input type="hidden" name="language" value="en">
          <div class="cf-hp" aria-hidden="true">
            <label for="cf-website">Website</label>
            <input id="cf-website" name="website" type="text" tabindex="-1" autocomplete="off">
          </div>
          <div class="cf-field">
            <label for="cf-topic">Topic</label>
            <select id="cf-topic" name="topic">{topic_opts}</select>
          </div>
          <div class="cf-grid">
            <div class="cf-field">
              <label for="cf-name">Your name *</label>
              <input id="cf-name" name="name" type="text" required autocomplete="name" placeholder="Jane Doe">
            </div>
            <div class="cf-field">
              <label for="cf-email">Email address *</label>
              <input id="cf-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com">
            </div>
          </div>
          <div class="cf-grid">
            <div class="cf-field">
              <label for="cf-country">Country</label>
              <input id="cf-country" name="country" type="text" autocomplete="country-name" placeholder="e.g. Belgium, Germany, Netherlands">
            </div>
            <div class="cf-field">
              <label for="cf-model">Vacuum / tool model or order ID (optional)</label>
              <input id="cf-model" name="model_or_order" type="text" placeholder="e.g. Dyson V15, Festool CTL 26, VAC-2026-...">
            </div>
          </div>
          <div class="cf-field">
            <label for="cf-message">Your question *</label>
            <textarea id="cf-message" name="message" required placeholder="Tell us which vacuum/tool you want to connect, which country you want shipping to, or your payment question..."></textarea>
          </div>
          <button type="submit" class="cf-btn" id="cf-submit">Send message</button>
          <div class="cf-alert ok" id="cf-ok" role="status" hidden></div>
          <div class="cf-alert err" id="cf-err" role="alert" hidden></div>
        </form>
        """
        sending_txt = "Sending..."
        send_txt = "Send message"
        ok_txt = "Thank you! Your message has been sent. We will reply by email."
        err_generic = "Could not send your message. Please check the fields or email us directly."
        body = f"""
        <h1>Contact &amp; seller details</h1>
        <p class="lead">Questions about measuring a port, requesting a specific vacuum model, international shipping, or payment options? Use the form below or email us directly.</p>
        {contact_form}
        <div class="callout emerald">
          <strong>Direct email (best for attaching photos):</strong> <a href="mailto:{email}">{email}</a>
        </div>
        <h2>Seller &amp; business registration</h2>
        <table class="kv-table">
          <tr><th>Trade name</th><td>{company}</td></tr>
          <tr><th>Owner</th><td>{owner}</td></tr>
          <tr><th>Business &amp; return address</th><td>{address}</td></tr>
          <tr><th>Chamber of Commerce (KvK)</th><td class="mono">{kvk}</td></tr>
          <tr><th>VAT ID (Btw-id)</th><td class="mono">{btw}</td></tr>
          <tr><th>Customer support</th><td><a href="mailto:{email}">{email}</a></td></tr>
          <tr><th>Shipping area &amp; carrier</th><td>{domain.shipping_area(lang)[0].upper()}{domain.shipping_area(lang)[1:]} via {_esc(settings.shop_carrier)} (ask above about other countries)</td></tr>
        </table>
        <h2>How to get the fastest help</h2>
        <ul>
          <li><strong>Before ordering:</strong> Mention the brand/model or send a photo of your hose or tool port next to a caliper or steel ruler.</li>
          <li><strong>About an existing order:</strong> Include your order number (e.g. <span class="mono">VAC-2026-0001</span>) so we can pull up your exact configuration directly.</li>
          <li><strong>Fit issue:</strong> See our <a href="{_esc(base)}/retour-en-pasgarantie?lang=en">Returns &amp; Fit Guarantee</a> page for our {settings.shop_fit_window_days}-day fit guarantee steps.</li>
        </ul>
        """
        title = "Contact & seller details"
    else:
        topics = [
            ("model_request", "Specifiek model stofzuiger of gereedschap aanvragen"),
            ("shipping_country", "Verzending naar een land dat niet bij het afrekenen staat"),
            ("payment_question", "Vraag over betaling, iDEAL of factuur"),
            ("measuring_help", "Hulp bij opmeten of conische aansluiting"),
            ("existing_order", "Vraag over mijn bestelling / pasgarantie"),
            ("other", "Overige vraag"),
        ]
        topic_opts = "".join(f'<option value="{v}">{_esc(lbl)}</option>' for v, lbl in topics)
        contact_form = f"""
        <form class="contact-form" id="contact-form" novalidate>
          <h2 style="margin-top:0">Stuur ons een bericht</h2>
          <p style="font-size:14px;color:var(--muted);margin-bottom:14px">Vraag een specifiek stofzuiger- of machinemodel aan, informeer naar verzending buiten de EU, of stel een vraag over betaling of opmeten.</p>
          <input type="hidden" name="form_token" value="{form_token}">
          <input type="hidden" name="language" value="nl">
          <div class="cf-hp" aria-hidden="true">
            <label for="cf-website">Website</label>
            <input id="cf-website" name="website" type="text" tabindex="-1" autocomplete="off">
          </div>
          <div class="cf-field">
            <label for="cf-topic">Onderwerp</label>
            <select id="cf-topic" name="topic">{topic_opts}</select>
          </div>
          <div class="cf-grid">
            <div class="cf-field">
              <label for="cf-name">Uw naam *</label>
              <input id="cf-name" name="name" type="text" required autocomplete="name" placeholder="Jan de Vries">
            </div>
            <div class="cf-field">
              <label for="cf-email">E-mailadres *</label>
              <input id="cf-email" name="email" type="email" required autocomplete="email" placeholder="naam@voorbeeld.nl">
            </div>
          </div>
          <div class="cf-grid">
            <div class="cf-field">
              <label for="cf-country">Land</label>
              <input id="cf-country" name="country" type="text" autocomplete="country-name" placeholder="bijv. Nederland, België, Duitsland">
            </div>
            <div class="cf-field">
              <label for="cf-model">Model stofzuiger / machine of bestelnummer (optioneel)</label>
              <input id="cf-model" name="model_or_order" type="text" placeholder="bijv. Dyson V15, Festool CTL 26, VAC-2026-...">
            </div>
          </div>
          <div class="cf-field">
            <label for="cf-message">Uw vraag *</label>
            <textarea id="cf-message" name="message" required placeholder="Vertel welk model u wilt aansluiten, naar welk land u wilt laten verzenden of wat uw vraag is..."></textarea>
          </div>
          <button type="submit" class="cf-btn" id="cf-submit">Bericht versturen</button>
          <div class="cf-alert ok" id="cf-ok" role="status" hidden></div>
          <div class="cf-alert err" id="cf-err" role="alert" hidden></div>
        </form>
        """
        sending_txt = "Versturen..."
        send_txt = "Bericht versturen"
        ok_txt = "Bedankt! Uw bericht is verstuurd. Wij antwoorden per e-mail."
        err_generic = "Versturen is niet gelukt. Controleer uw velden of mail ons rechtstreeks."
        body = f"""
        <h1>Contact &amp; bedrijfsgegevens</h1>
        <p class="lead">Twijfelt u over een maat, zoekt u een specifiek model, wilt u verzending naar het buitenland of heeft u een betaalvraag? Vul het formulier in of mail ons gerust.</p>
        {contact_form}
        <div class="callout emerald">
          <strong>Direct mailen (handig voor het meesturen van foto&rsquo;s):</strong> <a href="mailto:{email}">{email}</a>
        </div>
        <h2>Gegevens van de verkoper</h2>
        <table class="kv-table">
          <tr><th>Handelsnaam</th><td>{company}</td></tr>
          <tr><th>Eigenaar</th><td>{owner}</td></tr>
          <tr><th>Vestigings- &amp; retouradres</th><td>{address}</td></tr>
          <tr><th>KvK-nummer</th><td class="mono">{kvk}</td></tr>
          <tr><th>Btw-identificatienummer</th><td class="mono">{btw}</td></tr>
          <tr><th>Klantenservice</th><td><a href="mailto:{email}">{email}</a></td></tr>
          <tr><th>Verzendgebied &amp; vervoerder</th><td>{domain.shipping_area(lang)[0].upper()}{domain.shipping_area(lang)[1:]} via {_esc(settings.shop_carrier)} (vraag hierboven naar andere landen)</td></tr>
        </table>
        <h2>Snel geholpen worden</h2>
        <ul>
          <li><strong>Vóór uw bestelling:</strong> Vermeld merk en type, of mail een foto van uw slang of machinepoort met een schuifmaat of stalen liniaal erbij.</li>
          <li><strong>Over een bestelling:</strong> Vermeld uw bestelnummer (bijv. <span class="mono">VAC-2026-0001</span>), dan openen wij uw exacte configuratie direct terug.</li>
          <li><strong>Past een adapter niet?</strong> Bekijk onze pagina <a href="{_esc(base)}/retour-en-pasgarantie?lang=nl">Retour &amp; pasgarantie</a> voor onze {settings.shop_fit_window_days}-dagen pasgarantie.</li>
        </ul>
        """
        title = "Contact & bedrijfsgegevens"

    body += f"""
    <script>
      (function() {{
        const form = document.getElementById("contact-form");
        if (!form) return;
        const btn = document.getElementById("cf-submit");
        const okBox = document.getElementById("cf-ok");
        const errBox = document.getElementById("cf-err");
        // A language switch reloads this page: take along what was already typed, once
        const KEY = "vacuum_contact_switch";
        const typed = () => [...form.elements].filter((el) => el.id && el.name && el.id !== "cf-website");
        try {{
          const saved = JSON.parse(sessionStorage.getItem(KEY) || "{{}}");
          sessionStorage.removeItem(KEY);
          typed().forEach((el) => {{ if (saved[el.id]) el.value = saved[el.id]; }});
        }} catch (_) {{}}
        document.querySelectorAll("#lang-menu a[data-lang]").forEach((a) => a.addEventListener("click", () => {{
          try {{ sessionStorage.setItem(KEY, JSON.stringify(Object.fromEntries(typed().map((el) => [el.id, el.value])))); }} catch (_) {{}}
        }}));
        form.addEventListener("submit", async (e) => {{
          e.preventDefault();
          okBox.hidden = true;
          errBox.hidden = true;
          btn.disabled = true;
          btn.textContent = {json.dumps(sending_txt)};
          try {{
            const fd = new FormData(form);
            const payload = Object.fromEntries(fd.entries());
            const resp = await fetch("{_esc(base)}/api/contact", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify(payload),
            }});
            const data = await resp.json().catch(() => ({{}}));
            if (!resp.ok) {{
              const msg = Array.isArray(data.detail) ? data.detail.join(" ") : (data.detail || {json.dumps(err_generic)});
              throw new Error(msg);
            }}
            okBox.textContent = data.message || {json.dumps(ok_txt)};
            okBox.hidden = false;
            form.reset();
          }} catch (err) {{
            errBox.textContent = (err && err.message) ? err.message : {json.dumps(err_generic)};
            errBox.hidden = false;
          }} finally {{
            btn.disabled = false;
            btn.textContent = {json.dumps(send_txt)};
          }}
        }});
      }})();
    </script>
    """
    return _render_shell(settings=settings, lang=lang, active_slug="contact", title=title, body_html=body)


def render_terms_page(settings: Settings, raw_lang: str | None = "en") -> str:
    lang = page_lang(raw_lang)
    base = _esc(settings.external_path_prefix)
    email = _esc(settings.shop_support_email)
    carrier = _esc(settings.shop_carrier)
    days = settings.shop_fit_window_days

    if lang == "en":
        body = f"""
        <h1>Terms &amp; conditions</h1>
        <p class="lead">Clear, plain-language terms for custom 3D-printed vacuum hose adapters ordered from {_esc(settings.shop_company_name)}.</p>

        <h2>1. Seller identity</h2>
        <p>{_esc(settings.shop_company_name)} ({_esc(settings.shop_owner_name)}), {_esc(settings.shop_address)}. KvK: <span class="mono">{_esc(settings.shop_kvk)}</span>, VAT ID: <span class="mono">{_esc(settings.shop_btw_id)}</span>. Contact: <a href="mailto:{email}">{email}</a>.</p>

        <h2>2. Custom-made products &amp; compatibility</h2>
        <ul>
          <li>Every adapter is 3D-printed on demand in industrial PETG strictly according to the dimensions and options you select in the configurator.</li>
          <li>All adapters are compatible replacement/connection parts and are <strong>not</strong> official products of Festool, Dyson, Miele, Numatic, Kärcher, Bosch, Makita, Philips, or Shark.</li>
          <li><strong>Intended use &amp; safety:</strong> For dry vacuuming and dust extraction only (PETG is heat-resistant up to approx. 75 °C). Never use for compressed air, gas, drinking water, chemicals, or hot exhaust fumes.</li>
        </ul>

        <h2>3. Prices, VAT, and payment</h2>
        <ul>
          <li>{_vat_terms(lang)} The prices are: straight adapter <strong>€16.95</strong>; adapter with bend, flush edge, or stopper <strong>€21.95</strong>; each extra identical adapter in the same order <strong>€11.95</strong>.</li>
          <li>Shipping via {carrier}, based on the adapter subtotal before any discount:<ul>{_shipping_rates_html(lang)}</ul></li>
          <li>Payment is processed securely by Mollie B.V., via <strong>iDEAL</strong> in the Netherlands and via the methods Mollie offers you at checkout in other countries. Production starts automatically after payment is confirmed.</li>
        </ul>

        <h2>4. Production &amp; delivery</h2>
        <p>We deliver to {domain.shipping_area(lang)}.{_excluded_areas(lang)} After payment confirmation, your adapter is printed to order and handed over to {carrier}. You will receive an email confirmation upon ordering and a dispatch notification once posted.</p>

        <h2>5. Right of withdrawal (custom-made exception)</h2>
        <div class="callout amber">
          Because every adapter is manufactured to your chosen measurements and configuration, the standard 14-day statutory cooling-off period does not apply under Dutch law (<strong>Article 6:230p(f) of the Dutch Civil Code / BW</strong>).
        </div>
        <p>Your statutory rights regarding defective or non-conforming goods always remain fully intact. In addition, every order is covered by our <a href="{base}/retour-en-pasgarantie?lang=en">{days}-day Fit Guarantee</a>.</p>

        <h2>6. Fit guarantee &amp; complaints</h2>
        <ul>
          <li>If the delivered adapter deviates from the dimensions you ordered (measured on arrival), we reprint and ship a replacement <strong>free of charge</strong> within {days} days of delivery.</li>
          <li>If you accidentally entered the wrong measurement, we offer a subsidized reprint for <strong>€9.95 + shipping</strong> within {days} days of delivery.</li>
          <li>Complaints can be reported by email to <a href="mailto:{email}">{email}</a>; we will respond substantively as soon as possible.</li>
        </ul>

        <h2>7. Free personal-use STL downloads</h2>
        <p>The optional free STL downloads are provided for personal, non-commercial use only. Commercial resale of generated models or prints requires written permission from {_esc(settings.shop_company_name)}.</p>

        <h2>8. Governing law</h2>
        <p>All agreements are governed by the laws of the Netherlands. If you are a consumer living in another country, you also keep the protection of the mandatory consumer rules of that country.</p>
        """
        title = "Terms & conditions"
    else:
        body = f"""
        <h1>Algemene voorwaarden</h1>
        <p class="lead">Duidelijke voorwaarden in gewone taal voor op maat 3D-geprinte stofzuigeradapters van {_esc(settings.shop_company_name)}.</p>

        <h2>1. Identiteit van de ondernemer</h2>
        <p>{_esc(settings.shop_company_name)} ({_esc(settings.shop_owner_name)}), {_esc(settings.shop_address)}. KvK-nummer: <span class="mono">{_esc(settings.shop_kvk)}</span>, Btw-id: <span class="mono">{_esc(settings.shop_btw_id)}</span>. E-mail: <a href="mailto:{email}">{email}</a>.</p>

        <h2>2. Maatwerkproducten &amp; compatibiliteit</h2>
        <ul>
          <li>Elke adapter wordt op bestelling in slagvast PETG geprint op basis van de exacte maten en opties die u in de configurator kiest.</li>
          <li>Onze adapters zijn compatibele verloopstukken en zijn <strong>geen</strong> originele merkproducten van Festool, Dyson, Miele, Numatic, Kärcher, Bosch, Makita, Philips of Shark.</li>
          <li><strong>Veilig gebruik:</strong> Uitsluitend bedoeld voor stofzuigen en stofafzuiging (PETG is vormvast tot ca. 75 °C). Niet gebruiken voor perslucht, gas, drinkwater, chemicaliën of hete uitlaatgassen.</li>
        </ul>

        <h2>3. Prijzen, btw en betaling</h2>
        <ul>
          <li>{_vat_terms(lang)} De prijzen zijn: rechte adapter <strong>€16,95</strong>; adapter met bocht, uitlijning langs één rand of aanslagrand/stopper <strong>€21,95</strong>; iedere extra identieke adapter in dezelfde bestelling <strong>€11,95</strong>.</li>
          <li>Verzending via {carrier}, op basis van het adapterbedrag vóór eventuele korting:<ul>{_shipping_rates_html(lang)}</ul></li>
          <li>Betaling verloopt veilig via Mollie B.V.: in Nederland met <strong>iDEAL</strong>, in andere landen met de methoden die Mollie u bij het afrekenen toont. Na bevestiging van de betaling gaat uw adapter direct in productie.</li>
        </ul>

        <h2>4. Productie en levering</h2>
        <p>Wij leveren in {domain.shipping_area(lang)}.{_excluded_areas(lang)} Na bevestiging van de betaling wordt uw adapter op bestelling geprint en aangeboden bij {carrier}. U ontvangt direct een orderbevestiging per e-mail en een verzendbericht zodra uw pakket op de post gaat.</p>

        <h2>5. Uitsluiting herroepingsrecht (maatwerk)</h2>
        <div class="callout amber">
          Omdat elke adapter speciaal volgens uw opgegeven specificaties en maten wordt vervaardigd, is het wettelijke 14-dagen herroepingsrecht uitgesloten op grond van <strong>artikel 6:230p sub f van het Burgerlijk Wetboek (BW)</strong>.
        </div>
        <p>Uw wettelijke rechten bij een defect of niet-conform product blijven uiteraard volledig van kracht. Daarnaast geldt op elke bestelling onze <a href="{base}/retour-en-pasgarantie?lang=nl">{days}-dagen pasgarantie</a>.</p>

        <h2>6. Pasgarantie &amp; klachten</h2>
        <ul>
          <li>Wijkt de geleverde adapter af van de door u bestelde maat (gemeten bij ontvangst)? Dan printen en verzenden wij binnen {days} dagen na levering <strong>geheel kosteloos</strong> een nieuwe.</li>
          <li>Heeft u zelf een verkeerde maat opgemeten? Dan bieden wij binnen {days} dagen een herdruk op aangepaste maat aan voor <strong>€9,95 + verzendkosten</strong>.</li>
          <li>Klachten of vragen kunt u melden via <a href="mailto:{email}">{email}</a>; wij reageren zo spoedig mogelijk inhoudelijk.</li>
        </ul>

        <h2>7. Gratis STL-downloads voor persoonlijk gebruik</h2>
        <p>De gratis STL-downloads zijn uitsluitend bedoeld voor persoonlijk, niet-commercieel gebruik. Commerciële doorverkoop van de modellen of prints is niet toegestaan zonder schriftelijke toestemming van {_esc(settings.shop_company_name)}.</p>

        <h2>8. Toepasselijk recht</h2>
        <p>Op alle overeenkomsten is Nederlands recht van toepassing. Woont u als consument in een ander land, dan houdt u daarnaast de bescherming van de dwingende consumentenregels van dat land.</p>
        """
        title = "Algemene voorwaarden"
    return _render_shell(settings=settings, lang=lang, active_slug="voorwaarden", title=title, body_html=body)


def render_returns_page(settings: Settings, raw_lang: str | None = "en") -> str:
    lang = page_lang(raw_lang)
    email = _esc(settings.shop_support_email)
    carrier = _esc(settings.shop_carrier)
    days = settings.shop_fit_window_days

    if lang == "en":
        body = f"""
        <h1>Returns &amp; {days}-day Fit Guarantee</h1>
        <p class="lead">Custom adapters cannot be returned like off-the-shelf items, but we never leave you stuck with an adapter that does not fit.</p>

        <div class="summary-grid">
          <div class="summary-tile">
            <span class="tag free">FREE REPRINT</span>
            <strong>Our print or fit error</strong>
            <p style="margin:0;font-size:13.5px;color:var(--muted)">If the printed part deviates from your ordered size or a tested preset connector fails to lock, we reprint and ship free via {carrier}.</p>
          </div>
          <div class="summary-tile">
            <span class="tag reprint">€9.95 + shipping</span>
            <strong>Wrong measurement entered</strong>
            <p style="margin:0;font-size:13.5px;color:var(--muted)">Mis-measured by half a millimetre? Within {days} days we adjust the diameter and print a corrected replacement at cost.</p>
          </div>
          <div class="summary-tile">
            <span class="tag custom">CUSTOM-MADE</span>
            <strong>Standard withdrawal</strong>
            <p style="margin:0;font-size:13.5px;color:var(--muted)">Under art. 6:230p(f) BW, custom-printed parts have no 14-day return right. Email us immediately if printing hasn&rsquo;t started yet.</p>
          </div>
        </div>

        <h2>How to request a fit check or reprint (within {days} days)</h2>
        <ol>
          <li>Send an email to <a href="mailto:{email}">{email}</a> within <strong>{days} days of delivery</strong>.</li>
          <li>Include your <strong>order number</strong> (e.g. <span class="mono">VAC-2026-0001</span>), a short description of whether it is too tight or too loose, and a quick photo (ideally with a caliper or ruler on the port/adapter).</li>
          <li>If the delivered part is outside your specified dimension or damaged in transit, we queue a free replacement immediately — you do not need to pay return postage.</li>
          <li>If your original measurement needs adjustment, we agree on the corrected millimetre size together and send a one-click Mollie payment link for <strong>€9.95 + {carrier} shipping</strong>.</li>
        </ol>

        <h2>Need to cancel or edit right after ordering?</h2>
        <p>Because we print in small batches, email <a href="mailto:{email}">{email}</a> as soon as possible with your order number. If your part has not yet started printing, we can update the dimensions or cancel and refund in full free of charge.</p>

        <h2>Return address (only if requested)</h2>
        <p>{_esc(settings.shop_company_name)} — {_esc(settings.shop_owner_name)}<br>{_esc(settings.shop_address)}</p>
        """
        title = "Returns & fit guarantee"
    else:
        body = f"""
        <h1>Retourbeleid &amp; {days}-dagen pasgarantie</h1>
        <p class="lead">Een adapter op maat valt niet onder standaard ruilen, maar u blijft bij ons nooit zitten met een onderdeel dat niet past.</p>

        <div class="summary-grid">
          <div class="summary-tile">
            <span class="tag free">GRATIS HERDRUK</span>
            <strong>Onze maat- of printfout</strong>
            <p style="margin:0;font-size:13.5px;color:var(--muted)">Wijkt het geprinte onderdeel af van uw opgegeven maat of klikt een geteste preset-koppeling niet goed? Dan printen en verzenden wij gratis opnieuw via {carrier}.</p>
          </div>
          <div class="summary-tile">
            <span class="tag reprint">€9,95 + verzending</span>
            <strong>Zelf verkeerd gemeten</strong>
            <p style="margin:0;font-size:13.5px;color:var(--muted)">Een halve millimeter te strak of te ruim opgemeten? Binnen {days} dagen passen wij de maat aan en sturen een nieuwe print tegen kostprijs.</p>
          </div>
          <div class="summary-tile">
            <span class="tag custom">MAATWERK</span>
            <strong>Geen 14-dagen herroeping</strong>
            <p style="margin:0;font-size:13.5px;color:var(--muted)">Op maatwerk geldt geen standaard herroepingsrecht (art. 6:230p sub f BW). Nog niet geprint? Mail direct, dan passen we aan of annuleren gratis.</p>
          </div>
        </div>

        <h2>Zo werkt een melding of herdruk (binnen {days} dagen)</h2>
        <ol>
          <li>Stuur binnen <strong>{days} dagen na ontvangst</strong> een e-mail naar <a href="mailto:{email}">{email}</a>.</li>
          <li>Vermeld uw <strong>bestelnummer</strong> (bijv. <span class="mono">VAC-2026-0001</span>), geef kort aan of de adapter te strak of te ruim zit en stuur bij voorkeur een foto mee (met schuifmaat of liniaal).</li>
          <li>Wijkt onze print af van uw invoer of is het pakket beschadigd geleverd? Dan zetten wij direct kosteloos een nieuwe print in de wachtrij — terugsturen is meestal niet nodig.</li>
          <li>Moet uw opgegeven maat worden bijgesteld? Dan stemmen we samen de juiste nieuwe maat af en ontvangt u een Mollie-betaallink voor <strong>€9,95 + {carrier}-verzending</strong>.</li>
        </ol>

        <h2>Direct na bestellen een foutje ontdekt?</h2>
        <p>Mail zo snel mogelijk naar <a href="mailto:{email}">{email}</a> met uw bestelnummer. Zolang uw adapter nog niet op de printer ligt, passen wij de maten gratis aan of annuleren wij de bestelling volledig met terugbetaling.</p>

        <h2>Retouradres (alleen na overleg)</h2>
        <p>{_esc(settings.shop_company_name)} — {_esc(settings.shop_owner_name)}<br>{_esc(settings.shop_address)}</p>
        """
        title = "Retour & pasgarantie"
    return _render_shell(settings=settings, lang=lang, active_slug="retour", title=title, body_html=body)


def render_privacy_page(settings: Settings, raw_lang: str | None = "en") -> str:
    lang = page_lang(raw_lang)
    email = _esc(settings.shop_support_email)
    carrier = _esc(settings.shop_carrier)

    if lang == "en":
        body = f"""
        <h1>Privacy policy (GDPR / AVG)</h1>
        <p class="lead">We clearly separate data strictly needed to print and deliver your order from optional analytics. Analytics scripts only run after you give explicit consent.</p>

        <h2>1. Data controller</h2>
        <p>{_esc(settings.shop_company_name)} ({_esc(settings.shop_owner_name)}), {_esc(settings.shop_address)}. KvK: <span class="mono">{_esc(settings.shop_kvk)}</span>. Privacy contact: <a href="mailto:{email}">{email}</a>.</p>

        <h2>2. Order, payment, and shipping data (necessary for your order)</h2>
        <table class="kv-table">
          <tr><th>Name &amp; shipping address</th><td>To print your packing slip and deliver your parcel via {carrier} (legal basis: performance of contract).</td></tr>
          <tr><th>Email address</th><td>To send your order confirmation, dispatch notice, and handle contact or fit-guarantee requests (performance of contract).</td></tr>
          <tr><th>Adapter configuration &amp; order ID</th><td>To generate your 3D print file and reopen your exact dimensions for reorders or reprints under your <span class="mono">VAC-YYYY-NNNN</span> order number (performance of contract).</td></tr>
          <tr><th>Payment reference &amp; status</th><td>To verify your payment and meet statutory accounting obligations (legal obligation). We never store bank account numbers or card details; payments are handled by Mollie B.V.</td></tr>
          <tr><th>NL postcode lookup</th><td>When you type a Dutch postcode and house number at checkout, we query the public PDOK/Kadaster Locatieserver API to pre-fill street and city without sending your name or email.</td></tr>
          <tr><th>Abuse &amp; spam protection</th><td>IP addresses on contact form submissions, STL downloads, and admin logins are processed strictly for rate limiting and spam/brute-force prevention (legitimate interest).</td></tr>
        </table>

        <h2>3. Essential browser storage (always active, no consent required)</h2>
        <ul>
          <li><span class="mono">vacuum_cart_v1</span>: Remembers the adapters in your shopping cart.</li>
          <li><span class="mono">vacuum_checkout_v1</span>: Preserves your entered checkout address if a payment is interrupted so you do not have to retype it.</li>
          <li><span class="mono">vacuum_consent_v1</span>: Stores your cookie/analytics preference (<span class="mono">granted</span> or <span class="mono">denied</span>).</li>
        </ul>

        <h2>4. Analytics &amp; configurator telemetry (only after your consent)</h2>
        <p>Nothing in this category runs until you click <strong>Accept analytics</strong> in the consent banner:</p>
        <ul>
          <li><strong>Google Tag Manager (<span class="mono">GTM-PLHG9L2K</span>, Google Ireland Limited):</strong> Loaded only after opt-in consent to measure visits and page performance.</li>
          <li><strong>Configurator telemetry (<span class="mono">/api/telemetry</span>):</strong> Sent only after opt-in consent to log which adapter diameters and presets visitors try, helping us expand our verified model catalog.</li>
        </ul>
        <p>You can change or withdraw your consent at any time: <button type="button" onclick="window.openCookieSettings&&window.openCookieSettings()" style="padding:6px 12px;border-radius:7px;border:1px solid var(--border);background:var(--well);font:600 13px inherit;cursor:pointer">Change cookie settings</button></p>

        <h2>5. Service providers we share data with</h2>
        <ul>
          <li><strong>Mollie B.V. (Amsterdam, NL):</strong> Processes your payment.</li>
          <li><strong>{carrier} (The Netherlands):</strong> Receives your name and shipping address to deliver your parcel.</li>
          <li><strong>STRATO AG (EU):</strong> Sends transactional order, shipping, and contact confirmation emails.</li>
          <li><strong>PDOK / Kadaster (NL):</strong> Public Dutch address lookup (postcode and house number only).</li>
          <li><strong>Google Ireland Limited (Google Tag Manager):</strong> Only loaded when you explicitly grant analytics consent.</li>
        </ul>

        <h2>6. Retention periods</h2>
        <ul>
          <li><strong>Order and invoice records:</strong> Kept for <strong>7 years</strong> to comply with Dutch tax law (<em>fiscale bewaarplicht</em>).</li>
          <li><strong>Contact &amp; support messages:</strong> Deleted within <strong>2 years</strong> after your question or fit check is resolved.</li>
        </ul>

        <h2>7. Your privacy rights</h2>
        <p>Under the GDPR (AVG), you have the right to request access, correction, restriction, data portability, or deletion of your personal data (where not overridden by statutory tax retention). Email <a href="mailto:{email}">{email}</a> and we will respond within 14 days. You also have the right to lodge a complaint with the Dutch Data Protection Authority (<em>Autoriteit Persoonsgegevens</em>).</p>
        """
        title = "Privacy policy"
    else:
        body = f"""
        <h1>Privacyverklaring (AVG)</h1>
        <p class="lead">Wij maken duidelijk onderscheid tussen gegevens die nodig zijn voor uw bestelling en optionele analytics. Analytics-scripts worden pas geladen nadat u daarvoor toestemming geeft.</p>

        <h2>1. Verwerkingsverantwoordelijke</h2>
        <p>{_esc(settings.shop_company_name)} ({_esc(settings.shop_owner_name)}), {_esc(settings.shop_address)}. KvK-nummer: <span class="mono">{_esc(settings.shop_kvk)}</span>. Contact voor privacyvragen: <a href="mailto:{email}">{email}</a>.</p>

        <h2>2. Bestel-, betaal- en verzendgegevens (noodzakelijk)</h2>
        <table class="kv-table">
          <tr><th>Naam &amp; verzendadres</th><td>Voor het aanmaken van de pakbon en bezorging via {carrier} (grondslag: uitvoering overeenkomst).</td></tr>
          <tr><th>E-mailadres</th><td>Voor orderbevestiging, verzendbericht en afhandeling van contact- of pasgarantieverzoeken (uitvoering overeenkomst).</td></tr>
          <tr><th>Adapterconfiguratie &amp; bestelnummer</th><td>Voor het genereren van het 3D-printbestand en om uw exacte maten terug te vinden onder uw bestelnummer (<span class="mono">VAC-YYYY-NNNN</span>) bij nabestelling of herdruk (uitvoering overeenkomst).</td></tr>
          <tr><th>Betaalreferentie &amp; betaalstatus</th><td>Voor controle van uw betaling en onze wettelijke administratieplicht (wettelijke verplichting). Wij slaan geen bankrekeningnummers op; betalingen verlopen via Mollie B.V.</td></tr>
          <tr><th>Nederlandse postcode-aanvulling</th><td>Wanneer u bij het afrekenen een postcode en huisnummer invult, raadplegen wij de openbare PDOK/Kadaster Locatieserver om straat en woonplaats aan te vullen (zonder naam of e-mail mee te sturen).</td></tr>
          <tr><th>Beveiliging &amp; spampreventie</th><td>IP-adressen bij contactaanvragen, gratis STL-downloads en beheerderslogins worden uitsluitend gebruikt voor rate limiting en bescherming tegen spam of misbruik (gerechtvaardigd belang).</td></tr>
        </table>

        <h2>3. Functionele browseropslag (altijd actief, geen toestemming nodig)</h2>
        <ul>
          <li><span class="mono">vacuum_cart_v1</span>: Onthoudt de adapters in uw winkelwagen.</li>
          <li><span class="mono">vacuum_checkout_v1</span>: Bewaart uw ingevulde adresgegevens als een betaling wordt afgebroken zodat u deze niet opnieuw hoeft in te vullen.</li>
          <li><span class="mono">vacuum_consent_v1</span>: Slaat uw cookie- en analyticsvoorkeur op (<span class="mono">granted</span> of <span class="mono">denied</span>).</li>
        </ul>

        <h2>4. Analytics &amp; configurator-telemetrie (alleen na toestemming)</h2>
        <p>Onderstaande metingen starten pas wanneer u in de cookiemelding op <strong>Analytics accepteren</strong> klikt:</p>
        <ul>
          <li><strong>Google Tag Manager (<span class="mono">GTM-PLHG9L2K</span>, Google Ireland Limited):</strong> Wordt uitsluitend na toestemming geladen om bezoek en gebruik van de website te meten.</li>
          <li><strong>Configurator-telemetrie (<span class="mono">/api/telemetry</span>):</strong> Wordt uitsluitend na toestemming verstuurd om te zien welke diameters en presets worden getest, zodat wij onze modellenlijst kunnen uitbreiden.</li>
        </ul>
        <p>U kunt uw keuze op elk moment aanpassen of intrekken: <button type="button" onclick="window.openCookieSettings&&window.openCookieSettings()" style="padding:6px 12px;border-radius:7px;border:1px solid var(--border);background:var(--well);font:600 13px inherit;cursor:pointer">Cookie-instellingen wijzigen</button></p>

        <h2>5. Partijen waarmee wij gegevens delen</h2>
        <ul>
          <li><strong>Mollie B.V. (Amsterdam):</strong> Verwerkt uw betaling.</li>
          <li><strong>{carrier}:</strong> Ontvangt uw naam en bezorgadres om het pakket te bezorgen.</li>
          <li><strong>STRATO AG (EU):</strong> Verzorgt het verzenden van onze order-, verzend- en contactbevestigingsmails.</li>
          <li><strong>PDOK / Kadaster (NL):</strong> Openbare adresaanvulling op basis van postcode en huisnummer.</li>
          <li><strong>Google Ireland Limited (Google Tag Manager):</strong> Alleen actief wanneer u uitdrukkelijk toestemming geeft voor analytics.</li>
        </ul>

        <h2>6. Bewaartermijnen</h2>
        <ul>
          <li><strong>Bestel- en factuurgegevens:</strong> Bewaren wij <strong>7 jaar</strong> op grond van de wettelijke fiscale bewaarplicht van de Belastingdienst.</li>
          <li><strong>Contact- en supportberichten:</strong> Verwijderen wij uiterlijk <strong>2 jaar</strong> na afhandeling.</li>
        </ul>

        <h2>7. Uw rechten onder de AVG</h2>
        <p>U heeft recht op inzage, rectificatie, beperking, overdraagbaarheid of verwijdering van uw persoonsgegevens (voor zover de wettelijke bewaarplicht dit toestaat). Stuur hiervoor een e-mail naar <a href="mailto:{email}">{email}</a>; u ontvangt binnen 14 dagen bericht. Daarnaast kunt u een klacht indienen bij de Autoriteit Persoonsgegevens.</p>
        """
        title = "Privacyverklaring"
    return _render_shell(settings=settings, lang=lang, active_slug="privacy", title=title, body_html=body)
