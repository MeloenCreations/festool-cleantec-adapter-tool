"""Bilingual (NL / EN) SEO Adapter Combinations Directory (/adapters).

Dynamically generates every meaningful combination of top vacuum/hose connectors
and active models in the SQLite tool_models catalog, with direct deep links into
the pre-configured adapter builder.
"""

from __future__ import annotations

import html
import json
import re
from collections import defaultdict
from typing import Any
from urllib.parse import urlencode

from shop import consent
from shop.config import Settings

TOP_CONNECTORS: list[dict[str, Any]] = [
    {
        "id": "cleantec",
        "label_nl": "Festool CLEANTEC D27",
        "label_en": "Festool CLEANTEC D27",
        "short_nl": "Festool D27",
        "short_en": "Festool D27",
        "skip_brands": {"festool"},
        "params": {"preset": "festool-d27-to-32", "top": "cleantec"},
    },
    {
        "id": "dyson",
        "label_nl": "Dyson V6",
        "label_en": "Dyson V6",
        "short_nl": "Dyson V6",
        "short_en": "Dyson V6",
        "skip_brands": {"dyson"},
        "params": {"preset": "dyson-v6-to-32", "top": "dyson"},
    },
    {
        "id": "karcher35",
        "label_nl": "Kärcher DN 35 (WD / NT)",
        "label_en": "Kärcher DN 35 (WD / NT)",
        "short_nl": "Kärcher 35 mm",
        "short_en": "Kärcher 35 mm",
        "skip_brands": {"kärcher", "karcher"},
        "params": {"preset": "karcher-wd-mv-dn35", "top": "tube", "td": "35", "ts": "outer", "tl": "30"},
    },
    {
        "id": "miele35",
        "label_nl": "Miele 35 mm",
        "label_en": "Miele 35 mm",
        "short_nl": "Miele 35 mm",
        "short_en": "Miele 35 mm",
        "skip_brands": {"miele"},
        "params": {"preset": "miele-35-plain", "top": "tube", "td": "35", "ts": "inner", "tl": "30"},
    },
    {
        "id": "henry32",
        "label_nl": "Numatic Henry 32 mm",
        "label_en": "Numatic Henry 32 mm",
        "short_nl": "Henry 32 mm",
        "short_en": "Henry 32 mm",
        "skip_brands": {"numatic"},
        "params": {"preset": "henry-numatic-32", "top": "tube", "td": "32", "ts": "inner", "tl": "30"},
    },
    {
        "id": "workshop35",
        "label_nl": "35 mm bouwstofzuiger",
        "label_en": "35 mm workshop vacuum",
        "short_nl": "35 mm slang",
        "short_en": "35 mm hose",
        "skip_brands": {"kärcher", "karcher"},
        "params": {"preset": "bosch-karcher-dn35-plain", "top": "tube", "td": "35", "ts": "outer", "tl": "30"},
    },
]


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _slug_id(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "brand"


def _fmt_mm(val: float, lang: str) -> str:
    rounded = round(float(val), 1)
    s = f"{int(round(rounded))}" if abs(rounded - round(rounded)) < 1e-6 else f"{rounded:.1f}"
    return s.replace(".", ",") if lang == "nl" else s


def _fmt_query_num(val: float) -> str:
    rounded = round(float(val), 1)
    return str(int(round(rounded))) if abs(rounded - round(rounded)) < 1e-6 else f"{rounded:.1f}"


def build_combinations(
    models: list[dict[str, Any]],
    *,
    lang: str,
    base_prefix: str,
) -> list[dict[str, Any]]:
    """Build all meaningful top-connector × model adapter combinations with deep links."""
    nl = lang != "en"
    combos: list[dict[str, Any]] = []
    for m in models:
        brand = str(m["brand"]).strip()
        brand_low = brand.lower()
        model_no = str(m["model_number"]).strip()
        diam = float(m["diameter_mm"])
        meas = "inner" if m["measurement"] == "inner" else "outer"
        length = int(m.get("length_mm") or 28)
        desc = (
            str(m.get("description_nl") or m.get("description_en") or "").strip()
            if nl
            else str(m.get("description_en") or m.get("description_nl") or "").strip()
        )
        fit_label = (
            ("Adapter schuift over uw aansluiting" if meas == "inner" else "Adapter schuift in uw slang/mof")
            if nl
            else ("Adapter slides over your port" if meas == "inner" else "Adapter slides into your hose")
        )
        diam_disp = _fmt_mm(diam, lang)

        for top in TOP_CONNECTORS:
            if brand_low in top["skip_brands"]:
                continue
            # Avoid redundant 35mm workshop hose -> 35mm workshop vacuum hose pairs
            if top["id"] == "workshop35" and meas == "outer" and abs(diam - 35.0) < 0.01:
                continue

            top_label = top["label_nl"] if nl else top["label_en"]
            title = (
                f"{top_label} naar {brand} {model_no} adapter"
                if nl
                else f"{top_label} to {brand} {model_no} adapter"
            )
            q_params: list[tuple[str, str]] = [("lang", lang)]
            for k, v in top["params"].items():
                q_params.append((k, str(v)))
            q_params.extend(
                [
                    ("bd", _fmt_query_num(diam)),
                    ("bs", meas),
                    ("bl", str(length)),
                    ("brand", brand),
                    ("model", model_no),
                ]
            )
            href = f"{base_prefix}/?{urlencode(q_params)}"
            combos.append(
                {
                    "top_id": top["id"],
                    "top_label": top_label,
                    "brand": brand,
                    "model_number": model_no,
                    "description": desc,
                    "diameter_disp": diam_disp,
                    "fit_label": fit_label,
                    "length_mm": length,
                    "title": title,
                    "href": href,
                    "search_text": f"{top_label} {brand} {model_no} {desc} {diam_disp}mm".lower(),
                }
            )
    return combos


ADAPTERS_STYLE = """
  :root {
    --slate: #16202a;
    --slate-mid: #22303e;
    --slate-soft: #2e3f50;
    --canvas: #f2f5f8;
    --surface: #ffffff;
    --well: #f7f9fb;
    --ink: #131b23;
    --muted: #526170;
    --border: #d8e0e8;
    --border-strong: #bcc8d4;
    --cobalt: #1d5fd6;
    --cobalt-dark: #154ab0;
    --cobalt-wash: #ebf2fe;
    --emerald: #0f7a52;
    --emerald-wash: #e8f6f0;
    --font-ui: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    --font-mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0;
    background: var(--canvas);
    color: var(--ink);
    font: 15px/1.55 var(--font-ui);
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--cobalt); }
  .topbar {
    background: var(--slate);
    color: #fff;
    border-bottom: 1px solid #263544;
  }
  .topbar-inner {
    max-width: 1120px;
    margin: 0 auto;
    padding: 14px 20px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 11px;
    text-decoration: none;
    color: #fff;
  }
  .brand-mark {
    width: 36px;
    height: 36px;
    border-radius: 8px;
    background: var(--slate-mid);
    border: 1px solid var(--slate-soft);
    display: grid;
    place-items: center;
    flex: none;
  }
  .brand-name { font-size: 16px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.15; }
  .brand-sub { font-size: 12px; color: #9eb0c2; }
  .top-nav {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .nav-link {
    display: inline-flex;
    align-items: center;
    min-height: 36px;
    padding: 0 12px;
    border-radius: 7px;
    border: 1px solid var(--slate-soft);
    background: var(--slate-mid);
    color: #fff;
    text-decoration: none;
    font-size: 13px;
    font-weight: 600;
  }
  .nav-link:hover { background: var(--slate-soft); }
  .nav-link.active { background: var(--cobalt); border-color: var(--cobalt); }
  .lang-switch {
    display: inline-flex;
    border: 1px solid var(--slate-soft);
    border-radius: 7px;
    overflow: hidden;
    background: var(--slate-mid);
  }
  .lang-switch a {
    color: #9eb0c2;
    text-decoration: none;
    padding: 7px 11px;
    font-size: 12.5px;
    font-weight: 700;
  }
  .lang-switch a.active { background: var(--cobalt); color: #fff; }

  .hero {
    background: linear-gradient(180deg, #1b2836 0%, #16202a 100%);
    color: #fff;
    padding: 28px 20px 30px;
    border-bottom: 1px solid #263544;
  }
  .hero-inner { max-width: 1120px; margin: 0 auto; }
  .hero-kicker {
    display: inline-block;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #4ee6ae;
    margin-bottom: 8px;
  }
  .hero h1 {
    margin: 0;
    font-size: clamp(24px, 3.2vw, 34px);
    font-weight: 800;
    letter-spacing: -0.025em;
    line-height: 1.18;
  }
  .hero p {
    margin: 10px 0 0;
    max-width: 72ch;
    color: #c2d0de;
    font-size: 15px;
    line-height: 1.55;
  }

  main { max-width: 1120px; margin: 0 auto; padding: 22px 20px 56px; }
  .filter-panel {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 20px;
  }
  .search-input {
    width: 100%;
    min-height: 44px;
    padding: 10px 14px;
    border-radius: 9px;
    border: 1px solid var(--border-strong);
    font: inherit;
    font-size: 15px;
    color: var(--ink);
    background: #fff;
  }
  .search-input:focus { outline: none; border-color: var(--cobalt); box-shadow: 0 0 0 3px var(--cobalt-wash); }
  .pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    margin-top: 12px;
  }
  .pill-btn, .brand-jump {
    display: inline-flex;
    align-items: center;
    min-height: 36px;
    padding: 0 12px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--well);
    color: var(--ink);
    font: inherit;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
  }
  .pill-btn:hover, .brand-jump:hover { border-color: var(--cobalt); color: var(--cobalt); }
  .pill-btn.active { background: var(--slate); border-color: var(--slate); color: #fff; }
  .count-note { margin-top: 10px; font-size: 13px; color: var(--muted); }

  .brand-section {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 18px 20px 20px;
    margin-bottom: 18px;
  }
  .brand-section-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    flex-wrap: wrap;
    padding-bottom: 12px;
    margin-bottom: 14px;
    border-bottom: 1px solid var(--border);
  }
  .brand-section h2 {
    margin: 0;
    font-size: 20px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--slate);
  }
  .brand-meta { font-size: 13px; color: var(--muted); }

  .combo-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  .combo-card {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 12px 14px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--well);
    text-decoration: none;
    color: var(--ink);
    transition: border-color 0.12s ease, background 0.12s ease;
  }
  .combo-card:hover {
    border-color: var(--cobalt);
    background: var(--cobalt-wash);
  }
  .combo-info { min-width: 0; }
  .combo-title {
    font-size: 14.5px;
    font-weight: 700;
    color: var(--slate);
    line-height: 1.3;
  }
  .combo-sub {
    margin-top: 3px;
    font-size: 12.5px;
    color: var(--muted);
    line-height: 1.4;
  }
  .combo-sub .mono { font-family: var(--font-mono); font-weight: 600; color: var(--ink); }
  .combo-badges {
    margin-top: 6px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .combo-badge {
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    background: #fff;
    border: 1px solid var(--border);
    color: var(--ink);
  }
  .combo-badge.warn {
    background: #fdf3e7;
    border-color: #f0d4b2;
    color: #96490b;
  }
  .combo-badge.price {
    background: var(--emerald-wash);
    border-color: #b8e2cc;
    color: var(--emerald);
    font-family: var(--font-mono);
  }
  .empty-state {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 24px 20px;
    text-align: center;
    margin-bottom: 18px;
  }
  .empty-state h2 { margin: 0 0 6px; font-size: 18px; color: var(--slate); }
  .empty-state p { margin: 0 auto 14px; max-width: 54ch; font-size: 14px; color: var(--muted); }
  .empty-actions { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; }
  .btn-outline {
    display: inline-flex;
    align-items: center;
    min-height: 42px;
    padding: 0 16px;
    border-radius: 8px;
    background: var(--well);
    border: 1px solid var(--border-strong);
    color: var(--slate);
    text-decoration: none;
    font-weight: 700;
    font-size: 14px;
    cursor: pointer;
    font-family: inherit;
  }
  .btn-outline:hover { border-color: var(--cobalt); color: var(--cobalt); }
  .combo-cta {
    flex: none;
    padding: 7px 11px;
    border-radius: 7px;
    background: #fff;
    border: 1px solid var(--border-strong);
    color: var(--cobalt);
    font-size: 12.5px;
    font-weight: 700;
    white-space: nowrap;
  }
  .combo-card:hover .combo-cta { background: var(--cobalt); border-color: var(--cobalt); color: #fff; }

  .cta-banner {
    background: var(--slate);
    color: #fff;
    border-radius: 12px;
    padding: 20px 22px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    margin-top: 22px;
  }
  .cta-banner h2 { margin: 0 0 4px; font-size: 18px; color: #fff; }
  .cta-banner p { margin: 0; color: #b7c6d4; font-size: 14px; max-width: 58ch; }
  .cta-actions { display: flex; gap: 10px; flex-wrap: wrap; }
  .btn-primary {
    display: inline-flex;
    align-items: center;
    min-height: 42px;
    padding: 0 16px;
    border-radius: 8px;
    background: var(--cobalt);
    color: #fff;
    text-decoration: none;
    font-weight: 700;
    font-size: 14px;
  }
  .btn-primary:hover { background: var(--cobalt-dark); }
  .btn-ghost {
    display: inline-flex;
    align-items: center;
    min-height: 42px;
    padding: 0 16px;
    border-radius: 8px;
    background: var(--slate-mid);
    border: 1px solid var(--slate-soft);
    color: #fff;
    text-decoration: none;
    font-weight: 600;
    font-size: 14px;
  }
  .btn-ghost:hover { background: var(--slate-soft); }

  footer {
    max-width: 1120px;
    margin: 0 auto;
    padding: 0 20px 36px;
    font-size: 13px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
  }
  footer a { color: var(--muted); text-decoration: none; margin-right: 12px; }
  footer a:hover { color: var(--cobalt); text-decoration: underline; }

  @media (max-width: 780px) {
    .combo-grid { grid-template-columns: 1fr; }
  }
  @media (max-width: 600px) {
    .topbar-inner { padding: 12px 14px; }
    .hero { padding: 20px 14px 22px; }
    main { padding: 14px 12px 44px; }
    .filter-panel, .brand-section { padding: 14px 12px; }
    .combo-card { flex-direction: column; align-items: flex-start; gap: 8px; padding: 11px 12px; }
    .combo-cta { align-self: flex-start; }
  }
"""


def render_adapters_directory(
    models: list[dict[str, Any]],
    settings: Settings,
    raw_lang: str | None = "nl",
) -> str:
    lang = "en" if str(raw_lang or "").lower() == "en" else "nl"
    nl = lang == "nl"
    base = settings.external_path_prefix
    combos = build_combinations(models, lang=lang, base_prefix=base)

    by_brand: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in combos:
        by_brand[c["brand"]].append(c)
    sorted_brands = sorted(by_brand.keys(), key=lambda s: s.lower())

    nl_url = settings.absolute_url("/adapters?lang=nl")
    en_url = settings.absolute_url("/adapters?lang=en")
    canonical = en_url if not nl else nl_url
    og_image = settings.absolute_url("/static/blog/vacuum-hose-sizes.jpg")
    home_url = settings.absolute_url(f"/{'?lang=en' if not nl else ''}")

    if nl:
        title = "Alle stofzuigeradapter combinaties op merk & model — vacuumadapter.com"
        description = (
            f"Overzicht van {len(combos)} direct aanpasbare stofzuigeradapter combinaties voor Festool CLEANTEC D27, "
            f"Dyson V6, Kärcher, Miele en Numatic naar Makita, Bosch, DeWalt, Metabo en Mirka. Klik en stel direct op maat samen."
        )
        kicker = f"{len(combos)} GECATALOGISEERDE COMBINATIES · {len(sorted_brands)} MERKEN"
        h1 = "Alle stofzuigeradapter combinaties op merk & model"
        lead = (
            "Kies uw combinatie van stofzuiger (zoals Festool CLEANTEC D27, Dyson V6, Kärcher DN 35, Miele 35 mm of Numatic Henry) "
            "naar uw gereedschap of machine (zoals Makita BO5041, SP6000J, Bosch GKT 55 of DeWalt DWE7485). "
            "Elke link opent direct de configurator met de juiste diameter en passing alvast ingevuld."
        )
        search_ph = "Filter op merk, model of stofzuiger (bijv. Festool Makita BO5041, Dyson SP6000J, DeWalt)..."
        all_top_lbl = f"Alle aansluitingen ({len(combos)})"
        all_brand_lbl = f"Alle merken ({len(sorted_brands)})"
        cta_btn = "Open op maat →"
        verify_badge = "Meet zelf na"
        price_badge = "vanaf €16,95"
        ins_len_word = "insteeklengte"
        empty_h = "Geen adaptercombinatie gevonden"
        empty_p = "Uw zoekopdracht of filter gaf geen resultaten. Vul uw gemeten maten direct in de configurator in of vraag uw model aan."
        empty_reset = "Filters wissen"
        not_found_h = "Staat uw merk of modelcombinatie er niet bij?"
        not_found_p = "U kunt elke diameter van 10 tot 120 mm tot op 0,1 mm nauwkeurig zelf instellen, of uw machine via ons contactformulier doorgeven."
        not_found_cfg = "Zelf maat invullen"
        not_found_contact = "Model aanvragen"
    else:
        title = "All Vacuum Adapter Combinations by Brand & Model — vacuumadapter.com"
        description = (
            f"Directory of {len(combos)} ready-to-customize vacuum hose adapter combinations for Festool CLEANTEC D27, "
            f"Dyson V6, Kärcher, Miele, and Numatic to Makita, Bosch, DeWalt, Metabo, and Mirka tools."
        )
        kicker = f"{len(combos)} CATALOGED COMBINATIONS · {len(sorted_brands)} BRANDS"
        h1 = "All vacuum adapter combinations by brand & model"
        lead = (
            "Pick your exact pairing from vacuum hose (Festool CLEANTEC D27, Dyson V6, Kärcher DN 35, Miele 35 mm, or Numatic Henry) "
            "to your power tool or vacuum model (such as Makita BO5041, SP6000J, Bosch GKT 55, or DeWalt DWE7485). "
            "Every link opens the customizer with the verified diameter and fit direction pre-filled."
        )
        search_ph = "Filter by brand, model, or vacuum (e.g. Festool Makita BO5041, Dyson SP6000J, DeWalt)..."
        all_top_lbl = f"All vacuum hoses ({len(combos)})"
        all_brand_lbl = f"All brands ({len(sorted_brands)})"
        cta_btn = "Customize →"
        verify_badge = "Verify by measuring"
        price_badge = "from €16.95"
        ins_len_word = "insertion length"
        empty_h = "No matching adapter combination"
        empty_p = "Nothing matched your current search or filter. Enter your measured diameters directly in the builder or request your model."
        empty_reset = "Reset filters"
        not_found_h = "Don't see your brand or model combination?"
        not_found_p = "Enter any custom diameter from 10 to 120 mm in 0.1 mm steps in the builder, or request your model through our contact form."
        not_found_cfg = "Enter custom size"
        not_found_contact = "Request a model"

    # Build Schema.org CollectionPage + ItemList + BreadcrumbList
    item_list_elements = [
        {
            "@type": "ListItem",
            "position": idx,
            "name": c["title"],
            "url": settings.absolute_url(c["href"][len(base):] if base and c["href"].startswith(base) else c["href"]),
        }
        for idx, c in enumerate(combos[:60], start=1)
    ]
    ld_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": canonical,
                "url": canonical,
                "name": title,
                "description": description,
                "inLanguage": lang,
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": len(combos),
                    "itemListElement": item_list_elements,
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "vacuumadapter.com", "item": home_url},
                    {"@type": "ListItem", "position": 2, "name": "Adapters", "item": canonical},
                ],
            },
        ],
    }
    safe_ld = json.dumps(ld_graph, ensure_ascii=False).replace("<", "\\u003c")

    top_pills = [f'<button type="button" class="pill-btn active" data-top="all">{_esc(all_top_lbl)}</button>']
    for t in TOP_CONNECTORS:
        cnt = sum(1 for c in combos if c["top_id"] == t["id"])
        lbl = t["short_nl"] if nl else t["short_en"]
        top_pills.append(
            f'<button type="button" class="pill-btn" data-top="{_esc(t["id"])}">{_esc(lbl)} ({cnt})</button>'
        )

    brand_pills = [f'<button type="button" class="pill-btn active" data-brand="all">{_esc(all_brand_lbl)}</button>']
    for b in sorted_brands:
        b_cnt = len(by_brand[b])
        brand_pills.append(
            f'<button type="button" class="pill-btn" data-brand="{_esc(b.lower())}">{_esc(b)} ({b_cnt})</button>'
        )

    sections_html = []
    for brand in sorted_brands:
        b_combos = by_brand[brand]
        unique_models = sorted({c["model_number"] for c in b_combos})
        model_list_str = ", ".join(unique_models)
        cards_html = []
        for c in b_combos:
            desc_bit = f"{_esc(c['description'])} · " if c["description"] else ""
            cards_html.append(
                f'<a class="combo-card" href="{_esc(c["href"])}" data-top="{_esc(c["top_id"])}" data-brand="{_esc(brand.lower())}" data-search="{_esc(c["search_text"])}">'
                f'  <div class="combo-info">'
                f'    <div class="combo-title">{_esc(c["title"])}</div>'
                f'    <div class="combo-sub">{desc_bit}<span class="mono">Ø {_esc(c["diameter_disp"])} mm</span> · {_esc(c["fit_label"])} · {_esc(ins_len_word)} {c["length_mm"]} mm</div>'
                f'    <div class="combo-badges">'
                f'      <span class="combo-badge price">{_esc(price_badge)}</span>'
                f'      <span class="combo-badge warn">{_esc(verify_badge)}</span>'
                f'    </div>'
                f'  </div>'
                f'  <span class="combo-cta">{_esc(cta_btn)}</span>'
                f'</a>'
            )
        sec_heading = f"{brand} stofzuigeradapters" if nl else f"{brand} vacuum adapters"
        sections_html.append(
            f'<section class="brand-section" id="brand-{_esc(_slug_id(brand))}" data-brand-section="{_esc(brand.lower())}">'
            f'  <div class="brand-section-head">'
            f'    <h2>{_esc(sec_heading)}</h2>'
            f'    <div class="brand-meta">{_esc(model_list_str)}</div>'
            f'  </div>'
            f'  <div class="combo-grid">{"".join(cards_html)}</div>'
            f'</section>'
        )

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#16202a">
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  <title>{_esc(title)}</title>
  <meta name="description" content="{_esc(description)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <link rel="canonical" href="{_esc(canonical)}">
  <link rel="alternate" hreflang="nl" href="{_esc(nl_url)}">
  <link rel="alternate" hreflang="en" href="{_esc(en_url)}">
  <link rel="alternate" hreflang="x-default" href="{_esc(nl_url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="vacuumadapter.com">
  <meta property="og:title" content="{_esc(title)}">
  <meta property="og:description" content="{_esc(description)}">
  <meta property="og:url" content="{_esc(canonical)}">
  <meta property="og:image" content="{_esc(og_image)}">
  <meta property="og:locale" content="{"nl_NL" if nl else "en_US"}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{_esc(title)}">
  <meta name="twitter:description" content="{_esc(description)}">
  <meta name="twitter:image" content="{_esc(og_image)}">
  <script type="application/ld+json">{safe_ld}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>{ADAPTERS_STYLE}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="{_esc(base)}/?lang={lang}">
        <span class="brand-mark" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
            <path d="M5 4h14v5l-3 3v8H8v-8L5 9V4z" stroke="#4EE6AE" stroke-width="1.8" stroke-linejoin="round"/>
            <path d="M9 4v4.2M15 4v4.2" stroke="#8FB8FF" stroke-width="1.4"/>
          </svg>
        </span>
        <div>
          <div class="brand-name">vacuumadapter.com</div>
          <div class="brand-sub">by {_esc(settings.shop_company_name)}</div>
        </div>
      </a>
      <nav class="top-nav">
        <a class="nav-link" href="{_esc(base)}/?lang={lang}">{"Configurator" if nl else "Builder"}</a>
        <a class="nav-link active" href="{_esc(base)}/adapters?lang={lang}">{"Alle adapters" if nl else "All adapters"}</a>
        <a class="nav-link" href="{_esc(base)}/blog?lang={lang}">{"Kennisbank" if nl else "Blog"}</a>
        <a class="nav-link" href="{_esc(base)}/contact?lang={lang}">Contact</a>
        <div class="lang-switch" role="group" aria-label="Language">
          <a href="{_esc(base)}/adapters?lang=nl" class="{"active" if nl else ""}">NL</a>
          <a href="{_esc(base)}/adapters?lang=en" class="{"active" if not nl else ""}">EN</a>
        </div>
      </nav>
    </div>
  </header>

  <section class="hero">
    <div class="hero-inner">
      <div class="hero-kicker">{_esc(kicker)}</div>
      <h1>{_esc(h1)}</h1>
      <p>{_esc(lead)}</p>
    </div>
  </section>

  <main>
    <div class="filter-panel">
      <input id="adapter-dir-search" class="search-input" type="search" placeholder="{_esc(search_ph)}" autocomplete="off">
      <div class="pill-row" id="top-filter-pills">{"".join(top_pills)}</div>
      <div class="pill-row" id="brand-filter-pills" style="margin-top:8px">{"".join(brand_pills)}</div>
      <div class="count-note" id="adapter-count-note"></div>
    </div>

    <section class="empty-state" id="adapter-empty-state" hidden>
      <h2>{_esc(empty_h)}</h2>
      <p>{_esc(empty_p)}</p>
      <div class="empty-actions">
        <a class="btn-primary" href="{_esc(base)}/?lang={lang}">{_esc(not_found_cfg)}</a>
        <a class="btn-outline" href="{_esc(base)}/contact?lang={lang}">{_esc(not_found_contact)}</a>
        <button type="button" class="btn-outline" id="btn-empty-reset">{_esc(empty_reset)}</button>
      </div>
    </section>

    {"".join(sections_html)}

    <section class="cta-banner">
      <div>
        <h2>{_esc(not_found_h)}</h2>
        <p>{_esc(not_found_p)}</p>
      </div>
      <div class="cta-actions">
        <a class="btn-primary" href="{_esc(base)}/?lang={lang}">{_esc(not_found_cfg)}</a>
        <a class="btn-ghost" href="{_esc(base)}/contact?lang={lang}">{_esc(not_found_contact)}</a>
      </div>
    </section>
  </main>

  <footer>
    <div>
      <a href="{_esc(base)}/?lang={lang}">vacuumadapter.com</a>
      <a href="{_esc(base)}/adapters?lang={lang}">{"Alle adapters" if nl else "All adapters"}</a>
      <a href="{_esc(base)}/blog?lang={lang}">{"Kennisbank" if nl else "Blog"}</a>
      <a href="{_esc(base)}/contact?lang={lang}">Contact</a>
      <a href="{_esc(base)}/voorwaarden?lang={lang}">{"Voorwaarden" if nl else "Terms"}</a>
      <a href="{_esc(base)}/retour-en-pasgarantie?lang={lang}">{"Pasgarantie" if nl else "Fit guarantee"}</a>
      <a href="{_esc(base)}/privacy?lang={lang}">Privacy</a>
      <a href="#cookie-settings" onclick="window.openCookieSettings&&window.openCookieSettings();return false;">{"Cookie-instellingen" if nl else "Cookie settings"}</a>
    </div>
    <div>{_esc(settings.shop_company_name)} · Den Haag · KvK {_esc(settings.shop_kvk)}</div>
  </footer>
  {consent.render_consent_widget(base_prefix=base, lang=lang)}

  <script>
    (function() {{
      const searchEl = document.getElementById("adapter-dir-search");
      const topPills = Array.from(document.querySelectorAll("#top-filter-pills .pill-btn"));
      const brandPills = Array.from(document.querySelectorAll("#brand-filter-pills .pill-btn"));
      const cards = Array.from(document.querySelectorAll(".combo-card"));
      const sections = Array.from(document.querySelectorAll("[data-brand-section]"));
      const noteEl = document.getElementById("adapter-count-note");
      const emptyEl = document.getElementById("adapter-empty-state");
      const resetBtn = document.getElementById("btn-empty-reset");
      const isNl = {str(nl).lower()};
      let activeTop = "all";
      let activeBrand = "all";

      function applyFilter() {{
        const tokens = (searchEl.value || "").trim().toLowerCase().split(/\\s+/).filter(Boolean);
        let shown = 0;
        cards.forEach((card) => {{
          const topOk = activeTop === "all" || card.dataset.top === activeTop;
          const brandOk = activeBrand === "all" || card.dataset.brand === activeBrand;
          const hay = card.dataset.search || "";
          const qOk = tokens.every((t) => hay.includes(t));
          const vis = topOk && brandOk && qOk;
          card.hidden = !vis;
          if (vis) shown += 1;
        }});
        sections.forEach((sec) => {{
          const anyVis = Boolean(sec.querySelector(".combo-card:not([hidden])"));
          sec.hidden = !anyVis;
        }});
        if (emptyEl) emptyEl.hidden = shown > 0;
        noteEl.textContent = isNl
          ? `Toont ${{shown}} van ${{cards.length}} adaptercombinaties`
          : `Showing ${{shown}} of ${{cards.length}} adapter combinations`;
      }}

      topPills.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          activeTop = btn.dataset.top || "all";
          topPills.forEach((b) => b.classList.toggle("active", b === btn));
          applyFilter();
        }});
      }});
      brandPills.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const picked = btn.dataset.brand || "all";
          activeBrand = (picked !== "all" && activeBrand === picked) ? "all" : picked;
          brandPills.forEach((b) => b.classList.toggle("active", (b.dataset.brand || "all") === activeBrand));
          applyFilter();
        }});
      }});
      if (resetBtn) {{
        resetBtn.addEventListener("click", () => {{
          searchEl.value = "";
          activeTop = "all";
          activeBrand = "all";
          topPills.forEach((b) => b.classList.toggle("active", b.dataset.top === "all"));
          brandPills.forEach((b) => b.classList.toggle("active", b.dataset.brand === "all"));
          applyFilter();
          searchEl.focus();
        }});
      }}
      searchEl.addEventListener("input", applyFilter);
      applyFilter();
    }})();
  </script>
</body>
</html>"""
