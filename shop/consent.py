"""Shared bilingual cookie & analytics consent gate (blocks GTM & telemetry until opt-in)."""

from __future__ import annotations

import html


def _esc(val: str) -> str:
    return html.escape(val or "", quote=True)


def render_consent_widget(*, base_prefix: str = "", lang: str = "nl", gtm_id: str = "GTM-PLHG9L2K") -> str:
    """Return CSS + HTML + JS for the opt-in analytics consent banner and GTM loader.

    GTM and configurator telemetry NEVER run before the visitor explicitly grants consent
    (localStorage key: 'vacuum_consent_v1' === 'granted').
    """
    nl = str(lang).lower() != "en"
    privacy_href = f"{base_prefix}/privacy?lang={'nl' if nl else 'en'}"
    if nl:
        title = "Cookies & statistieken"
        desc = (
            "Wij gebruiken functionele opslag voor uw winkelwagen en adresgegevens. "
            "Alleen met uw toestemming laden wij Google Tag Manager en anonieme configurator-statistieken "
            "om de website te verbeteren."
        )
        privacy_lbl = "Lees privacyverklaring"
        deny_lbl = "Alleen noodzakelijk"
        accept_lbl = "Analytics accepteren"
    else:
        title = "Cookies & analytics"
        desc = (
            "We use essential storage for your shopping cart and checkout details. "
            "Only with your consent do we load Google Tag Manager and anonymous configurator analytics "
            "to improve the site."
        )
        privacy_lbl = "Read privacy policy"
        deny_lbl = "Essential only"
        accept_lbl = "Accept analytics"

    return f"""
<style>
  .consent-banner {{
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 95;
    background: #1C1F1D;
    color: #F1F0EB;
    border-top: 1.5px solid #FF6314;
    padding: 14px clamp(16px, 4.5vw, 64px) calc(14px + env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px 24px;
    font: 15px/1.45 'Barlow', system-ui, sans-serif;
  }}
  .consent-banner[hidden] {{ display: none !important; }}
  .consent-copy {{ flex: 1 1 340px; min-width: 0; }}
  .consent-copy strong {{ display: inline; font-weight: 600; color: #F1F0EB; margin-right: 6px; }}
  .consent-copy a {{ color: #FF8A4D; text-decoration: underline; text-underline-offset: 3px; }}
  .consent-actions {{ display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }}
  .consent-btn {{
    min-height: 44px;
    padding: 0 16px;
    border-radius: 0;
    font: 600 15px/1 'Barlow', system-ui, sans-serif;
    cursor: pointer;
    border: 1.5px solid #F1F0EB;
    background: transparent;
    color: #F1F0EB;
  }}
  .consent-btn:hover {{ border-color: #FF8A4D; color: #FF8A4D; }}
  .consent-btn.primary {{ background: #FF6314; border-color: #FF6314; color: #1C1F1D; }}
  .consent-btn.primary:hover {{ background: #ff7935; border-color: #ff7935; color: #1C1F1D; }}
  @media (max-width: 600px) {{
    .consent-actions {{ width: 100%; display: grid; grid-template-columns: 1fr 1fr; }}
    .consent-btn {{ text-align: center; }}
  }}
</style>
<aside class="consent-banner" id="cookie-consent-banner" role="dialog" aria-live="polite" aria-label="{_esc(title)}" hidden>
  <div class="consent-copy">
    <strong id="consent-title">{_esc(title)}</strong>
    <span id="consent-desc">{_esc(desc)}</span>
    <a id="consent-privacy-link" href="{_esc(privacy_href)}">{_esc(privacy_lbl)}</a>
  </div>
  <div class="consent-actions">
    <button type="button" class="consent-btn" id="btn-consent-deny">{_esc(deny_lbl)}</button>
    <button type="button" class="consent-btn primary" id="btn-consent-accept">{_esc(accept_lbl)}</button>
  </div>
</aside>
<script>
(function() {{
  const KEY = "vacuum_consent_v1";
  const GTM_ID = "{_esc(gtm_id)}";
  let gtmLoaded = false;

  function loadGtmOnce() {{
    if (gtmLoaded) return;
    gtmLoaded = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = window.gtag || function() {{ window.dataLayer.push(arguments); }};
    window.gtag("js", new Date());
    const s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtm.js?id=" + encodeURIComponent(GTM_ID);
    document.head.appendChild(s);
  }}

  function getChoice() {{
    try {{ return localStorage.getItem(KEY) || ""; }} catch (_) {{ return ""; }}
  }}

  window.vacuumHasAnalyticsConsent = function() {{
    return getChoice() === "granted";
  }};

  window.openCookieSettings = function() {{
    const banner = document.getElementById("cookie-consent-banner");
    if (banner) banner.hidden = false;
  }};

  function applyChoice(choice) {{
    try {{ localStorage.setItem(KEY, choice); }} catch (_) {{}}
    const banner = document.getElementById("cookie-consent-banner");
    if (banner) banner.hidden = true;
    if (choice === "granted") loadGtmOnce();
  }}

  const existing = getChoice();
  if (existing === "granted") {{
    loadGtmOnce();
  }} else if (existing !== "denied") {{
    const banner = document.getElementById("cookie-consent-banner");
    if (banner) banner.hidden = false;
  }}

  const denyBtn = document.getElementById("btn-consent-deny");
  const acceptBtn = document.getElementById("btn-consent-accept");
  if (denyBtn) denyBtn.addEventListener("click", function() {{ applyChoice("denied"); }});
  if (acceptBtn) acceptBtn.addEventListener("click", function() {{ applyChoice("granted"); }});
}})();
</script>
"""
