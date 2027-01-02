"""Shared visual chrome (self-hosted fonts, tokens, header, mobile menu, footer) for all public pages."""

from __future__ import annotations

import html
from typing import Any

from shop import domain
from shop.config import Settings, home_path


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


CHROME_CSS = """
  :root {
    --paper: #F1F0EB;
    --panel: #E5E6E1;
    --field: #FBFAF7;
    --ink: #1C1F1D;
    --ink-2: #5A5E58;
    --ink-2-panel: #4F534D;
    --tile-line: #7F8179;
    --hairline: #BDBBB0;
    --orange: #FF6314;
    --orange-tint: #FFD9C4;
    --orange-on-dark: #FF8A4D;
    --orange-text: #B23A00;
    --green: #23613A;
    --part: #A9B8BD;
    --part-line: #5E7078;
    --grid: #BCC1B8;
    --font-body: 'Barlow', system-ui, sans-serif;
    --font-head: 'Barlow Semi Condensed', 'Barlow', system-ui, sans-serif;
    --font-num: 'IBM Plex Mono', ui-monospace, monospace;
    --gutter: clamp(20px, 4.5vw, 64px);
    --rule: 1.5px solid var(--ink);
  }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  html { scroll-behavior: smooth; }
  @media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
  body {
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 400 17px/1.5 var(--font-body);
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--ink); text-underline-offset: 4px; }
  a:hover { color: var(--orange-text); }
  button, input, select, textarea { font: inherit; color: inherit; }
  button { cursor: pointer; }
  :focus-visible { outline: 3px solid var(--ink); outline-offset: 2px; box-shadow: 0 0 0 2px var(--field); }

  .va-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px 32px;
    padding: 14px var(--gutter);
    border-bottom: var(--rule);
    background: var(--paper);
    position: relative;
  }
  .va-wordmark {
    font: 700 24px/1.1 var(--font-head);
    text-decoration: none;
    color: var(--ink);
    letter-spacing: -0.01em;
    padding: 6px 0;
    margin-right: auto;
  }
  .va-wordmark:hover { color: var(--orange-text); }
  .va-desktop-nav {
    display: flex;
    align-items: center;
    gap: 4px 28px;
    font-weight: 500;
  }
  .va-desktop-nav a {
    text-decoration: none;
    padding: 8px 0;
    border-bottom: 2px solid transparent;
  }
  .va-desktop-nav a.active {
    border-bottom-color: var(--orange);
    font-weight: 600;
  }
  .va-header-right {
    display: flex;
    align-items: center;
    gap: 22px;
    font-weight: 500;
  }
  .va-header-right a { text-decoration: none; padding: 8px 0; }
  .va-mobile-menu { display: none; position: relative; flex: none; }
  .va-mobile-menu summary {
    list-style: none;
    font-weight: 600;
    padding: 8px 0;
    cursor: pointer;
    user-select: none;
  }
  .va-mobile-menu summary::-webkit-details-marker { display: none; }
  .va-mobile-drawer {
    position: absolute;
    right: calc(-1 * var(--gutter));
    top: calc(100% + 14px);
    z-index: 60;
    width: 260px;
    background: var(--ink);
    color: var(--paper);
    padding: 12px 24px 20px;
    display: flex;
    flex-direction: column;
    font-size: 19px;
    border-left: var(--rule);
    border-bottom: var(--rule);
  }
  .va-mobile-drawer a {
    color: var(--paper);
    text-decoration: none;
    padding: 10px 0;
    border-bottom: 1px solid #303431;
  }
  .va-mobile-drawer a:last-child { border-bottom: 0; }
  .va-mobile-drawer a:hover { color: var(--orange-on-dark); }
  .va-mobile-drawer a.active { color: var(--orange-on-dark); font-weight: 600; }

  .va-footer {
    border-top: var(--rule);
    padding: 36px var(--gutter) 44px;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 28px 48px;
    font-size: 15px;
    line-height: 1.55;
    background: var(--paper);
    color: var(--ink);
  }
  .va-footer-links {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .va-footer a { color: var(--ink); }
  .va-footer a:hover { color: var(--orange-text); }

  @media (max-width: 1023px) {
    .va-desktop-nav, .va-header-right { display: none; }
    .va-mobile-menu { display: block; }
    .va-header { padding: 8px 20px; }
    .va-wordmark { font-size: 22px; }
    .va-mobile-drawer { right: -20px; top: calc(100% + 8px); }
    .va-footer { padding: 28px 20px 36px; }
  }
"""


def render_font_links(base: str) -> str:
    return (
        f'  <link rel="preload" as="font" type="font/woff2" href="{_esc(base)}/static/fonts/barlow-latin-400-normal.woff2" crossorigin>\n'
        f'  <link rel="preload" as="font" type="font/woff2" href="{_esc(base)}/static/fonts/barlow-semi-condensed-latin-600-normal.woff2" crossorigin>\n'
        f'  <link rel="stylesheet" href="{_esc(base)}/static/fonts/fonts.css">\n'
        f'  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">\n'
        f'  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">\n'
        f'  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">\n'
        f'  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">'
    )


def render_site_header(
    *,
    settings: Settings,
    lang: str,
    active: str = "",
    switch_nl_href: str | None = None,
    switch_en_href: str | None = None,
    show_language: bool = True,
) -> str:
    nl = lang != "en"
    base = settings.external_path_prefix
    other_href = switch_en_href if nl else switch_nl_href
    if not other_href:
        other_href = f"{base}/?lang={'en' if nl else 'nl'}"
    other_label = "English" if nl else "Nederlands"
    # An order page has one language, the order's, so there is nothing to switch to
    language_link = f'<a href="{_esc(other_href)}">{_esc(other_label)}</a>' if show_language else ""
    nav_items = [
        ("adapters", f"{base}/adapters?lang={lang}", "Alle adapters" if nl else "All adapters"),
        ("meetgids", f"{base}/meetgids?lang={lang}", "Meetgids" if nl else "Measuring guide"),
        ("blog", f"{base}/blog?lang={lang}", "Kennisbank" if nl else "Guides"),
        ("contact", f"{base}/contact?lang={lang}", "Contact"),
    ]
    desktop_links = "".join(
        f'<a href="{_esc(href)}" class="{"active" if active == key else ""}">{_esc(lbl)}</a>'
        for key, href, lbl in nav_items
    )
    mobile_links = "".join(
        f'<a href="{_esc(href)}" class="{"active" if active == key else ""}">{_esc(lbl)}</a>'
        for key, href, lbl in nav_items
    )
    home_href = f"{base}{home_path(lang)}"
    cart_lbl = "Configurator" if nl else "Builder"
    return f"""
  <header class="va-header">
    <a class="va-wordmark" href="{_esc(home_href)}">vacuumadapter</a>
    <nav class="va-desktop-nav" aria-label="{"Hoofdnavigatie" if nl else "Main navigation"}">
      {desktop_links}
    </nav>
    <div class="va-header-right">
      {language_link}
      <a href="{_esc(home_href)}#samenstellen">{_esc(cart_lbl)}</a>
    </div>
    <details class="va-mobile-menu" id="va-mobile-menu">
      <summary>Menu</summary>
      <nav class="va-mobile-drawer" aria-label="{"Mobiel menu" if nl else "Mobile menu"}">
        {mobile_links}
        <a href="{_esc(home_href)}#samenstellen">{_esc(cart_lbl)}</a>
        {language_link}
      </nav>
    </details>
  </header>
  <script>
    (function(){{
      const m = document.getElementById("va-mobile-menu");
      if (!m) return;
      document.addEventListener("keydown", function(e){{ if (e.key === "Escape" && m.open) m.open = false; }});
      m.querySelectorAll("a").forEach(function(a){{ a.addEventListener("click", function(){{ m.open = false; }}); }});
    }})();
  </script>
"""


def render_site_footer(*, settings: Settings, lang: str) -> str:
    nl = lang != "en"
    base = settings.external_path_prefix
    email = _esc(settings.shop_support_email)
    if nl:
        disclaimer = (
            f"Verzending met PostNL naar {domain.shipping_area(lang)}. Compatibel onderdeel. Geen officieel product "
            "van de genoemde merken. Alleen voor stofafzuiging en stofzuigen. Niet geschikt voor perslucht, "
            "gas, drinkwater of hete uitlaatgassen."
        )
    else:
        disclaimer = (
            f"Shipping via PostNL to {domain.shipping_area(lang)}. Compatible part. Not an official "
            "product of the listed brands. For dust extraction and vacuuming only. Not suitable for compressed "
            "air, gas, drinking water, or hot exhaust gases."
        )
    return f"""
  <footer class="va-footer">
    <div>
      <strong>{_esc(settings.shop_company_name)}</strong><br>
      {_esc(settings.shop_address)}<br>
      KvK {_esc(settings.shop_kvk)}<br>
      Btw-id {_esc(settings.shop_btw_id)}<br>
      <a href="mailto:{email}">{email}</a>
    </div>
    <div class="va-footer-links">
      <a href="{_esc(base)}/adapters?lang={lang}">{"Alle adaptercombinaties" if nl else "All adapter combinations"}</a>
      <a href="{_esc(base)}/meetgids?lang={lang}">{"Volledige meetgids met foto’s" if nl else "Full photo measuring guide"}</a>
      <a href="{_esc(base)}/retour-en-pasgarantie?lang={lang}">{"Retour en pasgarantie" if nl else "Returns & fit guarantee"}</a>
      <a href="{_esc(base)}/voorwaarden?lang={lang}">{"Algemene voorwaarden" if nl else "Terms & conditions"}</a>
      <a href="{_esc(base)}/privacy?lang={lang}">{"Privacyverklaring" if nl else "Privacy policy"}</a>
      <a href="#cookie-settings" onclick="window.openCookieSettings&&window.openCookieSettings();return false;">{"Cookie-instellingen" if nl else "Cookie settings"}</a>
    </div>
    <div>{disclaimer}</div>
  </footer>
"""
