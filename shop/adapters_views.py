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

import generate
from shop import chrome, consent, domain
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
        "params": {"preset": "karcher-wd-mv-dn35", "top": "tube", "td": "35", "ts": "inner", "tl": "30"},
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


# Shown at the top until there are enough paid orders to rank by; mirrors DIRECT_COMBOS on the homepage.
FEATURED_COMBOS = [
    ("cleantec", "Makita", "BO5041"),
    ("dyson", "Mirka", "DEROS"),
    ("henry32", "Bosch Professional", "GEX 125"),
    ("miele35", "DeWalt", "DWE7485"),
]
BEST_SELLER_MIN_ORDERS = 2
BEST_SELLER_MIN_COMBOS = 3
TOP_SECTION_SIZE = 6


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


def _combo_svg(cfg: domain.Configuration, ev: domain.EvaluationResult) -> str:
    """Draw the adapter's cross-section to scale, with the buyer's own parts in blue-grey.

    The vacuum end is on the left, as in the configurator drawing. All cards share one scale,
    so a 63 mm adapter looks bigger than a 25 mm one; only oversized ones are shrunk to fit.
    """
    top_od, top_id, top_h = generate.top_dims(
        cfg.top_style, float(cfg.top_diameter or 28.0), cfg.top_measurement,
        cfg.top_length, cfg.wall_thickness, cfg.optimize, cfg.print_allowance,
    )
    low_od, low_id, low_h = float(ev.tube_od_mm or 0), float(ev.tube_id_mm or 0), cfg.bottom_length
    cone = max(8.0, abs(low_od - top_od) * 0.7, abs(low_id - top_id) * 0.7)
    total = top_h + cone + low_h

    width, height, stub, wall = 130.0, 84.0, 12.0, 3.0
    k = min(1.0, (width - 2 * stub) / total, (height - 2) / (max(top_od, low_od) + 2 * wall))
    x0 = (width - total * k) / 2
    x1, x2, x3 = x0 + top_h * k, x0 + (top_h + cone) * k, x0 + total * k
    mid = height / 2

    def mirrored(points: list[tuple[float, float]]) -> str:
        upper = [f"{x:.1f} {mid - d * k / 2:.1f}" for x, d in points]
        lower = [f"{x:.1f} {mid + d * k / 2:.1f}" for x, d in reversed(points)]
        return f"M{'L'.join(upper + lower)}Z"

    def part(d: float, adapter_slides_over: bool, xa: float, xb: float) -> str:
        if adapter_slides_over:
            return mirrored([(xa, d), (xb, d)])
        return mirrored([(xa, d + 2 * wall), (xb, d + 2 * wall)]) + mirrored([(xa, d), (xb, d)])

    if cfg.top_style == "cleantec":
        top_part = part(36.0, True, 0, x1 - 6 * k)
        bore = [(x0, 36.2), (x1 - 6 * k, 36.2), (x1, top_id)]
    elif cfg.top_style == "dyson":
        top_part = part(34.1, False, 0, x1)
        bore = [(x0, top_id), (x1, top_id)]
    else:
        top_part = part(float(cfg.top_diameter or 0), cfg.top_measurement == "inner", 0, x1)
        bore = [(x0, top_id), (x1, top_id)]
    low_part = part(float(cfg.bottom_diameter or 0), cfg.bottom_measurement == "inner", x2, width)
    body = mirrored([(x0, top_od), (x1, top_od), (x2, low_od), (x3, low_od)])
    air = mirrored([*bore, (x2, low_id), (x3, low_id)])
    return (
        f'<svg class="combo-drawing" viewBox="0 0 {width:.0f} {height:.0f}" aria-hidden="true">'
        f'<path class="part" d="{top_part}{low_part}"/><path class="wall" d="{body}{air}"/></svg>'
    )


def _top_combos(
    combos: list[dict[str, Any]], paid_orders: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], bool]:
    """Return the combinations for the top section and whether they are real best sellers."""
    counts: dict[tuple[str, str, str], int] = defaultdict(int)
    for order in paid_orders:
        if order.get("order_type") != "initial":
            continue
        ordered = set()
        for item in domain.order_items(order):
            cfg = item.get("config") or {}
            ordered.add((
                str(cfg.get("preset_id") or ""),
                str(cfg.get("bottom_brand") or "").lower(),
                str(cfg.get("bottom_model") or "").lower(),
            ))
        for key in ordered:
            counts[key] += 1

    presets = {t["id"]: t["params"]["preset"] for t in TOP_CONNECTORS}

    def sold(c: dict[str, Any]) -> int:
        return counts.get((presets[c["top_id"]], c["brand"].lower(), c["model_number"].lower()), 0)

    best = sorted((c for c in combos if sold(c) >= BEST_SELLER_MIN_ORDERS), key=sold, reverse=True)
    if len(best) >= BEST_SELLER_MIN_COMBOS:
        return best[:TOP_SECTION_SIZE], True
    by_key = {(c["top_id"], c["brand"], c["model_number"]): c for c in combos}
    return [by_key[k] for k in FEATURED_COMBOS if k in by_key], False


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
                    "measurement": meas,
                    "fit_label": fit_label,
                    "length_mm": length,
                    "title": title,
                    "href": href,
                    "search_text": f"{top_label} {brand} {model_no} {desc} {diam_disp}mm".lower(),
                    "query": urlencode(q_params),
                    "cart_label": f"{top_label} → {brand} {model_no}",
                }
            )
    return combos


def catalog_summary(models: list[dict[str, Any]]) -> dict[str, Any]:
    """Return live total combination count and per-brand combination counts."""
    combos = build_combinations(models, lang="nl", base_prefix="")
    counts: dict[str, int] = defaultdict(int)
    for c in combos:
        counts[c["brand"]] += 1
    brands = [
        {"brand": b, "count": counts[b]}
        for b in sorted(counts.keys(), key=lambda s: s.lower())
    ]
    return {"total": len(combos), "brands": brands}


ADAPTERS_STYLE = """
  .hero {
    background: var(--paper);
    color: var(--ink);
    padding: clamp(32px, 4.5vw, 56px) var(--gutter);
    border-bottom: var(--rule);
  }
  .hero-kicker {
    display: inline-block;
    font: 600 13px/1.2 var(--font-num);
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--green);
    margin-bottom: 10px;
  }
  .hero h1 {
    margin: 0;
    font: 600 clamp(36px, 4.2vw, 56px)/1.02 var(--font-head);
    letter-spacing: -0.015em;
    max-width: 22ch;
  }
  .hero p {
    margin: 12px 0 0;
    max-width: 68ch;
    color: var(--ink-2);
    font-size: 18px;
    line-height: 1.5;
  }

  main { padding: clamp(24px, 4vw, 44px) var(--gutter) 64px; }
  .filter-panel {
    background: var(--panel);
    border: var(--rule);
    padding: 18px;
    margin-bottom: 24px;
  }
  .search-input {
    width: 100%;
    height: 52px;
    padding: 0 14px;
    border: var(--rule);
    font: inherit;
    font-size: 17px;
    color: var(--ink);
    background: var(--field);
  }
  .pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
  }
  .pill-btn {
    display: inline-flex;
    align-items: center;
    min-height: 40px;
    padding: 0 13px;
    border: 1.5px solid var(--tile-line);
    background: var(--field);
    color: var(--ink);
    font: 500 15px/1 var(--font-body);
    cursor: pointer;
  }
  .pill-btn:hover { border-color: var(--ink); }
  .pill-btn.active { background: var(--ink); border-color: var(--ink); color: var(--paper); }
  .count-note { margin-top: 12px; font: 500 15px/1.4 var(--font-body); color: var(--ink-2-panel); }

  .brand-section {
    background: var(--field);
    border: var(--rule);
    padding: 20px 22px 24px;
    margin-bottom: 20px;
  }
  .brand-section-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    flex-wrap: wrap;
    padding-bottom: 12px;
    margin-bottom: 16px;
    border-bottom: var(--rule);
  }
  .brand-section h2 {
    margin: 0;
    font: 600 26px/1.15 var(--font-head);
    color: var(--ink);
  }
  .brand-meta { font-size: 15px; color: var(--ink-2); }

  .combo-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .combo-card {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 14px 16px;
    border: 1.5px solid var(--tile-line);
    background: var(--paper);
    color: var(--ink);
  }
  .combo-card:hover {
    border-color: var(--ink);
    background: var(--orange-tint);
    color: var(--ink);
  }
  .combo-info { min-width: 0; }
  .combo-head { display: flex; align-items: center; gap: 14px; }
  .combo-drawing { flex: none; width: 116px; height: 75px; }
  .combo-drawing path { fill-rule: evenodd; stroke-linejoin: round; }
  .combo-drawing .part { fill: var(--part); stroke: var(--part-line); stroke-width: 0.75; }
  .combo-drawing .wall { fill: var(--ink); }
  .combo-title {
    font: 600 18px/1.25 var(--font-head);
    color: var(--ink);
  }
  .combo-sub {
    margin-top: 4px;
    font-size: 15px;
    color: var(--ink-2);
    line-height: 1.4;
  }
  .combo-sub .mono { font-family: var(--font-num); font-weight: 600; color: var(--ink); }
  .combo-badges {
    margin-top: 8px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .combo-badge {
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    font-size: 13px;
    font-weight: 600;
    background: var(--field);
    border: 1px solid var(--tile-line);
    color: var(--ink);
  }
  .combo-badge.warn {
    background: var(--panel);
    border-color: var(--ink);
    color: var(--ink);
  }
  .combo-badge.price {
    background: var(--field);
    border-color: var(--green);
    color: var(--green);
    font-family: var(--font-num);
  }
  .combo-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: auto;
  }
  .combo-cart, .combo-cta {
    flex: 1 1 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 44px;
    padding: 0 14px;
    border: var(--rule);
    border-radius: 0;
    color: var(--ink);
    font: 600 15px/1.2 var(--font-body);
    text-decoration: none;
    white-space: nowrap;
  }
  .combo-cart { position: relative; z-index: 1; background: var(--orange); }
  .combo-cta { background: var(--field); }
  @media (hover: hover) {
    .combo-cart:hover { background: #ff7935; }
    .combo-cta:hover { background: var(--ink); color: var(--paper); }
  }
  /* The configurator link covers the whole card; the cart button and status sit above it. */
  .combo-cta::after { content: ""; position: absolute; inset: 0; }
  .combo-confirm, .combo-status {
    position: relative;
    z-index: 1;
    padding: 12px;
    border: var(--rule);
    background: var(--field);
    font-size: 15px;
    line-height: 1.4;
  }
  .combo-confirm strong { display: block; font-size: 17px; }
  .combo-confirm .combo-actions { margin-top: 10px; }
  .combo-confirm .combo-cta::after { content: none; }
  .combo-status { border-color: var(--green); }
  .combo-status:empty { display: none; }
  .combo-status.error { border-color: var(--orange-text); }
  .combo-status a { display: inline-block; padding: 6px 0; font-weight: 600; }

  .cart-bar { display: none; }
  @media (max-width: 820px) {
    .cart-bar {
      position: fixed;
      left: 0;
      right: 0;
      bottom: 0;
      z-index: 50;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 20px calc(10px + env(safe-area-inset-bottom, 0px));
      background: var(--ink);
      color: var(--paper);
    }
    .cart-bar a { color: var(--paper); font-size: 15px; }
    .cart-bar-total { font: 600 18px/1.2 var(--font-num); }
    .cart-bar-note { font-size: 13px; color: #C9CBC4; }
    .cart-bar .btn-primary { flex: none; color: var(--ink); }
    .consent-banner:not([hidden]) ~ .cart-bar { display: none; }
    body.has-cart { padding-bottom: 96px; }
  }

  .empty-state {
    background: var(--panel);
    border: var(--rule);
    padding: 28px 22px;
    text-align: center;
    margin-bottom: 20px;
  }
  .empty-state h2 { margin: 0 0 8px; font: 600 26px/1.15 var(--font-head); color: var(--ink); }
  .empty-state p { margin: 0 auto 16px; max-width: 54ch; font-size: 16px; color: var(--ink-2-panel); }
  .empty-actions { display: flex; justify-content: center; flex-wrap: wrap; gap: 12px; }
  .btn-primary {
    display: inline-flex;
    align-items: center;
    min-height: 48px;
    padding: 0 20px;
    background: var(--orange);
    border: var(--rule);
    color: var(--ink);
    text-decoration: none;
    font-weight: 600;
    font-size: 16px;
  }
  .btn-primary:hover { background: #ff7935; color: var(--ink); }
  .btn-outline {
    display: inline-flex;
    align-items: center;
    min-height: 48px;
    padding: 0 18px;
    background: var(--field);
    border: var(--rule);
    color: var(--ink);
    text-decoration: none;
    font-weight: 600;
    font-size: 16px;
    cursor: pointer;
  }
  .btn-outline:hover { background: var(--ink); color: var(--paper); }

  .cta-banner {
    background: var(--ink);
    color: var(--paper);
    border: var(--rule);
    padding: 28px 24px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    margin-top: 24px;
  }
  .cta-banner h2 { margin: 0 0 6px; font: 600 28px/1.1 var(--font-head); color: var(--paper); }
  .cta-banner p { margin: 0; color: #C9CBC4; font-size: 16px; max-width: 58ch; }
  .cta-actions { display: flex; gap: 12px; flex-wrap: wrap; }
  .btn-ghost {
    display: inline-flex;
    align-items: center;
    min-height: 48px;
    padding: 0 18px;
    background: transparent;
    border: 1.5px solid var(--paper);
    color: var(--paper);
    text-decoration: none;
    font-weight: 600;
    font-size: 16px;
  }
  .btn-ghost:hover { color: var(--orange-on-dark); border-color: var(--orange-on-dark); }

  @media (max-width: 820px) {
    .combo-grid { grid-template-columns: 1fr; }
  }
  @media (max-width: 600px) {
    .filter-panel, .brand-section { padding: 14px; }
  }
"""


def render_adapters_directory(
    models: list[dict[str, Any]],
    settings: Settings,
    raw_lang: str | None = "nl",
    paid_orders: list[dict[str, Any]] | None = None,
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
        cta_btn = "Open in configurator"
        cart_btn = "Voeg toe aan winkelwagen"
        checkout_btn = "Afrekenen"
        best_h, best_p = "Meest besteld", "Op basis van betaalde bestellingen in deze shop."
        featured_h, featured_p = "Uitgelichte combinaties", "Een paar voorbeelden. Zoek hierboven op uw eigen merk of model."
        cart_copy = {
            "yes": "Ja, toevoegen",
            "no": "Nee, maat aanpassen",
            "added": "{qty}× in uw winkelwagen.",
            "view": "Bekijk winkelwagen",
            "count": "{n} in winkelwagen",
            "shipping": "incl. €{eur} verzending ({land})",
            "free": "incl. gratis verzending",
            "full": "Uw winkelwagen is vol: maximaal {max} verschillende adapters per bestelling.",
            "max_qty": "U heeft al het maximum van {max} stuks van deze adapter in uw winkelwagen.",
            "failed": "Toevoegen is niet gelukt. Open de adapter in de configurator om te bestellen.",
        }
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
        cta_btn = "Open in customizer"
        cart_btn = "Add to cart"
        checkout_btn = "Checkout"
        best_h, best_p = "Most ordered", "Based on paid orders in this shop."
        featured_h, featured_p = "Featured combinations", "A few examples. Search above for your own brand or model."
        cart_copy = {
            "yes": "Yes, add it",
            "no": "No, change size",
            "added": "{qty}× in your cart.",
            "view": "View cart",
            "count": "{n} in cart",
            "shipping": "incl. €{eur} shipping ({land})",
            "free": "incl. free shipping",
            "full": "Your cart is full: {max} different adapters per order at most.",
            "max_qty": "You already have the maximum of {max} of this adapter in your cart.",
            "failed": "Could not add this adapter. Open it in the customizer to order.",
        }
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

    cart_js = json.dumps(
        {
            "copy": cart_copy,
            "cartUrl": f"{base}/?lang={lang}#cart-card",
            "telemetryUrl": f"{base}/api/telemetry",
            "nl": nl,
            "price": {
                "straight": domain.PRICE_STRAIGHT_CENTS,
                "complex": domain.PRICE_COMPLEX_CENTS,
                "extra": domain.PRICE_EXTRA_IDENTICAL_CENTS,
            },
            "countries": {
                code: {
                    "name": domain.country_name(code, lang),
                    "shipping": c["shipping_cents"],
                    "freeFrom": c["free_from_cents"],
                }
                for code, c in domain.SHIPPING_COUNTRIES.items()
            },
            "maxItems": domain.MAX_CART_ITEMS,
            "maxQty": domain.QUANTITY_MAX,
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")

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


    def render_card(c: dict[str, Any]) -> str:
        cfg, _ = domain.from_query_string(c["query"], default_lang=lang)
        ev = domain.evaluate(cfg)
        desc_bit = f"{_esc(c['description'])} · " if c["description"] else ""
        drawing = cart_html = ""
        # The cart gets what the configurator would open for this link; sizes it rejects get no button.
        if ev.valid:
            drawing = _combo_svg(cfg, ev)
            machine = f"Ø {c['diameter_disp']} mm ({c['brand']} {c['model_number']})"
            if cfg.top_style == "tube":
                vac = f"Ø {_fmt_mm(float(cfg.top_diameter or 0), lang)} mm ({'stofzuiger' if nl else 'vacuum'})"
                sizes = f"{vac} {'en' if nl else 'and'} {machine}"
            else:
                sizes = machine
            if nl:
                question = f"{sizes}, klopt dit?"
                side = "buitenkant van de aansluiting" if c["measurement"] == "inner" else "binnenkant van de aansluiting of slang"
                hint = f"Meet bij uw {c['brand']} de {side}."
            else:
                question = f"{sizes}, is this right?"
                side = "outside of the port" if c["measurement"] == "inner" else "inside of the port or hose"
                hint = f"On your {c['brand']}, measure the {side}."
            cart_html = (
                f'<button type="button" class="combo-cart" data-config="{_esc(json.dumps(cfg.to_dict(), ensure_ascii=False, separators=(",", ":")))}"'
                f' data-label="{_esc(c["cart_label"])}" data-question="{_esc(question)}" data-hint="{_esc(hint)}"'
                f' aria-label="{_esc(cart_btn)}: {_esc(c["title"])}">{_esc(cart_btn)}</button>'
            )
        return (
            f'<div class="combo-card" data-top="{_esc(c["top_id"])}" data-brand="{_esc(c["brand"].lower())}" data-search="{_esc(c["search_text"])}">'
            f'<div class="combo-info">'
            f'<div class="combo-head">{drawing}<div class="combo-title">{_esc(c["title"])}</div></div>'
            f'<div class="combo-sub">{desc_bit}<span class="mono">Ø {_esc(c["diameter_disp"])} mm</span> · {_esc(c["fit_label"])} · {_esc(ins_len_word)} {c["length_mm"]} mm</div>'
            f'<div class="combo-badges">'
            f'<span class="combo-badge price">{_esc(price_badge)}</span>'
            f'<span class="combo-badge warn">{_esc(verify_badge)}</span>'
            f'</div></div>'
            f'<div class="combo-actions">{cart_html}'
            f'<a class="combo-cta" href="{_esc(c["href"])}" aria-label="{_esc(cta_btn)}: {_esc(c["title"])}">{_esc(cta_btn)}</a></div>'
            f'<div class="combo-confirm" role="group" hidden></div>'
            f'<div class="combo-status" role="status"></div>'
            f'</div>'
        )

    top_combos, is_best = _top_combos(combos, paid_orders or [])
    top_section = ""
    if top_combos:
        top_section = (
            f'<section class="brand-section" id="top-combos">'
            f'<div class="brand-section-head"><h2>{_esc(best_h if is_best else featured_h)}</h2>'
            f'<div class="brand-meta">{_esc(best_p if is_best else featured_p)}</div></div>'
            f'<div class="combo-grid">{"".join(render_card(c) for c in top_combos)}</div>'
            f'</section>'
        )

    sections_html = []
    for brand in sorted_brands:
        b_combos = by_brand[brand]
        unique_models = sorted({c["model_number"] for c in b_combos})
        model_list_str = ", ".join(unique_models)
        cards_html = []
        for c in b_combos:
            cards_html.append(render_card(c))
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
  <meta name="theme-color" content="#F1F0EB">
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
{chrome.render_font_links(base)}
  <style>{chrome.CHROME_CSS}{ADAPTERS_STYLE}</style>
</head>
<body>
  {chrome.render_site_header(
      settings=settings,
      lang=lang,
      active="adapters",
      switch_nl_href=f"{base}/adapters?lang=nl",
      switch_en_href=f"{base}/adapters?lang=en",
  )}

  <section class="hero">
    <div class="hero-kicker">{_esc(kicker)}</div>
    <h1>{_esc(h1)}</h1>
    <p>{_esc(lead)}</p>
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

    {top_section}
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

  {chrome.render_site_footer(settings=settings, lang=lang)}
  {consent.render_consent_widget(base_prefix=base, lang=lang)}
  <div class="cart-bar" id="cart-bar" hidden>
    <div>
      <div class="cart-bar-total" id="cart-bar-total"></div>
      <div class="cart-bar-note" id="cart-bar-note"></div>
      <a href="{_esc(base)}/?lang={lang}#cart-card" id="cart-bar-count"></a>
    </div>
    <a class="btn-primary" href="{_esc(base)}/?lang={lang}&amp;checkout=1">{_esc(checkout_btn)}</a>
  </div>

  <script>
    (function() {{
      const searchEl = document.getElementById("adapter-dir-search");
      const topPills = Array.from(document.querySelectorAll("#top-filter-pills .pill-btn"));
      const brandPills = Array.from(document.querySelectorAll("#brand-filter-pills .pill-btn"));
      const cards = Array.from(document.querySelectorAll("[data-brand-section] .combo-card"));
      const topSection = document.getElementById("top-combos");
      const sections = Array.from(document.querySelectorAll("[data-brand-section]"));
      const noteEl = document.getElementById("adapter-count-note");
      const emptyEl = document.getElementById("adapter-empty-state");
      const resetBtn = document.getElementById("btn-empty-reset");
      const isNl = {str(nl).lower()};
      let activeTop = "all";
      let activeBrand = "all";

      function initFromUrl() {{
        const params = new URLSearchParams(location.search);
        const rawBrand = (params.get("brand") || "").trim().toLowerCase();
        const rawTop = (params.get("top") || "").trim().toLowerCase();
        const rawQ = (params.get("q") || "").trim();
        if (rawBrand) {{
          const match = brandPills.find((b) => (b.dataset.brand || "") === rawBrand);
          if (match) activeBrand = rawBrand;
        }}
        if (rawTop) {{
          const matchTop = topPills.find((b) => (b.dataset.top || "") === rawTop);
          if (matchTop) activeTop = rawTop;
        }}
        if (rawQ) searchEl.value = rawQ;
        topPills.forEach((b) => b.classList.toggle("active", (b.dataset.top || "all") === activeTop));
        brandPills.forEach((b) => b.classList.toggle("active", (b.dataset.brand || "all") === activeBrand));
      }}

      function syncFilterUrl() {{
        try {{
          const params = new URLSearchParams(location.search);
          if (activeBrand !== "all") params.set("brand", activeBrand); else params.delete("brand");
          if (activeTop !== "all") params.set("top", activeTop); else params.delete("top");
          const qVal = (searchEl.value || "").trim();
          if (qVal) params.set("q", qVal); else params.delete("q");
          const qs = params.toString();
          history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
        }} catch (_) {{}}
      }}

      function applyFilter(updateUrl) {{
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
        if (topSection) topSection.hidden = tokens.length > 0 || activeTop !== "all" || activeBrand !== "all";
        if (emptyEl) emptyEl.hidden = shown > 0;
        noteEl.textContent = isNl
          ? `Toont ${{shown}} van ${{cards.length}} adaptercombinaties`
          : `Showing ${{shown}} of ${{cards.length}} adapter combinations`;
        if (updateUrl) syncFilterUrl();
      }}

      topPills.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          activeTop = btn.dataset.top || "all";
          topPills.forEach((b) => b.classList.toggle("active", b === btn));
          applyFilter(true);
        }});
      }});
      brandPills.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const picked = btn.dataset.brand || "all";
          activeBrand = (picked !== "all" && activeBrand === picked) ? "all" : picked;
          brandPills.forEach((b) => b.classList.toggle("active", (b.dataset.brand || "all") === activeBrand));
          applyFilter(true);
        }});
      }});
      if (resetBtn) {{
        resetBtn.addEventListener("click", () => {{
          searchEl.value = "";
          activeTop = "all";
          activeBrand = "all";
          topPills.forEach((b) => b.classList.toggle("active", b.dataset.top === "all"));
          brandPills.forEach((b) => b.classList.toggle("active", b.dataset.brand === "all"));
          applyFilter(true);
          searchEl.focus();
        }});
      }}
      searchEl.addEventListener("input", () => applyFilter(true));
      initFromUrl();
      applyFilter(false);
    }})();

    // Direct add to cart (same localStorage cart the configurator and checkout use)
    (function() {{
      const SHOP = {cart_js};
      const CART_KEY = "vacuum_cart_v1";
      const fill = (text, vals) => text.replace(/\\{{(\\w+)\\}}/g, (_, k) => vals[k]);
      const token = (p) => `${{p}}_${{Date.now().toString(36)}}_${{Math.random().toString(36).slice(2, 10)}}`;

      function readCart() {{
        try {{
          const parsed = JSON.parse(localStorage.getItem(CART_KEY) || "[]");
          return Array.isArray(parsed) ? parsed.filter((x) => x && x.config) : [];
        }} catch (_) {{ return []; }}
      }}
      // Same adapter = same values for everything except display language. Lines added in the
      // configurator lack some server-side keys and keep an unused vacuum diameter for D27/V6.
      function sameAdapter(a, b) {{
        const skip = ["lang", "lead_in_chamfer"];
        if (b.top_style !== "tube") skip.push("top_diameter", "top_measurement", "top_length");
        return Object.keys(b).every((k) => skip.includes(k) || a[k] === b[k]);
      }}
      function storedId(store, key, prefix) {{
        let id = store.getItem(key);
        if (!id) {{ id = token(prefix); store.setItem(key, id); }}
        return id;
      }}
      function sendCartAdd(config) {{
        if (!window.vacuumHasAnalyticsConsent || !window.vacuumHasAnalyticsConsent()) return;
        try {{
          fetch(SHOP.telemetryUrl, {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            keepalive: true,
            body: JSON.stringify({{
              event_type: "cart_add", configuration: config, quantity: 1,
              visitor_id: storedId(localStorage, "vacuum_visitor_v1", "v"),
              session_id: storedId(sessionStorage, "vacuum_session_v1", "s"),
              referrer: document.referrer || "",
            }}),
          }}).catch(() => {{}});
        }} catch (_) {{}}
      }}
      function showStatus(el, text, isError) {{
        el.classList.toggle("error", isError);
        el.textContent = text + " ";
        const link = document.createElement("a");
        link.href = SHOP.cartUrl;
        link.textContent = SHOP.copy.view;
        el.appendChild(link);
      }}

      function eur(cents) {{
        const s = (cents / 100).toFixed(2);
        return SHOP.nl ? s.replace(".", ",") : s;
      }}
      // Same rules as calcCartTotals() in the configurator; the server prices the order itself.
      function renderCartBar() {{
        const cart = readCart();
        let subtotal = 0, count = 0;
        cart.forEach((it) => {{
          const c = it.config;
          const complex = Math.abs(Number(c.angle || 0)) > 1e-6 || c.alignment === "edge" || (c.stopper_side && c.stopper_side !== "none");
          const qty = Math.max(1, Math.min(SHOP.maxQty, Math.floor(Number(it.quantity || 1))));
          subtotal += (complex ? SHOP.price.complex : SHOP.price.straight) + (qty - 1) * SHOP.price.extra;
          count += qty;
        }});
        // The country last chosen at checkout, as saved by the configurator
        let land = SHOP.countries.NL;
        try {{ land = SHOP.countries[JSON.parse(localStorage.getItem("vacuum_checkout_v1") || "{{}}").country] || land; }} catch (_) {{}}
        const shipping = land.freeFrom !== null && subtotal >= land.freeFrom ? 0 : land.shipping;
        document.getElementById("cart-bar").hidden = count === 0;
        document.body.classList.toggle("has-cart", count > 0);
        document.getElementById("cart-bar-total").textContent = "€" + eur(subtotal + shipping);
        document.getElementById("cart-bar-note").textContent = shipping ? fill(SHOP.copy.shipping, {{ eur: eur(shipping), land: land.name }}) : SHOP.copy.free;
        document.getElementById("cart-bar-count").textContent = fill(SHOP.copy.count, {{ n: count }});
      }}

      function addToCart(btn) {{
        const status = btn.closest(".combo-card").querySelector(".combo-status");
        const config = JSON.parse(btn.dataset.config);
        const cart = readCart();
        let line = cart.find((it) => sameAdapter(it.config, config));
        if (line && Number(line.quantity) >= SHOP.maxQty) {{
          showStatus(status, fill(SHOP.copy.max_qty, {{ max: SHOP.maxQty }}), true);
          return;
        }}
        if (!line && cart.length >= SHOP.maxItems) {{
          showStatus(status, fill(SHOP.copy.full, {{ max: SHOP.maxItems }}), true);
          return;
        }}
        if (line) {{
          line.quantity = (Number(line.quantity) || 1) + 1;
        }} else {{
          line = {{ id: token("c"), config, quantity: 1, label: btn.dataset.label }};
          cart.push(line);
        }}
        try {{
          localStorage.setItem(CART_KEY, JSON.stringify(cart));
        }} catch (_) {{
          showStatus(status, SHOP.copy.failed, true);
          return;
        }}
        showStatus(status, fill(SHOP.copy.added, {{ qty: line.quantity }}), false);
        renderCartBar();
        sendCartAdd(config);
      }}

      let openConfirm = null;
      function closeConfirm() {{
        if (!openConfirm) return;
        openConfirm.box.hidden = true;
        openConfirm.box.replaceChildren();
        openConfirm.actions.hidden = false;
        openConfirm = null;
      }}
      function askSize(btn) {{
        closeConfirm();
        const card = btn.closest(".combo-card");
        const box = card.querySelector(".combo-confirm");
        const actions = btn.closest(".combo-actions");
        card.querySelector(".combo-status").textContent = "";

        const question = document.createElement("strong");
        question.textContent = btn.dataset.question;
        const hint = document.createElement("span");
        hint.textContent = btn.dataset.hint;
        const yes = document.createElement("button");
        yes.type = "button";
        yes.className = "combo-cart";
        yes.textContent = SHOP.copy.yes;
        yes.addEventListener("click", () => {{ closeConfirm(); addToCart(btn); btn.focus({{ preventScroll: true }}); }});
        const no = document.createElement("a");
        no.className = "combo-cta";
        no.href = actions.querySelector(".combo-cta").href;
        no.textContent = SHOP.copy.no;
        const row = document.createElement("div");
        row.className = "combo-actions";
        row.append(yes, no);

        box.setAttribute("aria-label", btn.dataset.question);
        box.append(question, hint, row);
        box.hidden = false;
        actions.hidden = true;
        openConfirm = {{ box, actions }};
        yes.focus({{ preventScroll: true }});
      }}

      document.querySelectorAll(".combo-cart").forEach((btn) => btn.addEventListener("click", () => askSize(btn)));
      document.addEventListener("keydown", (e) => {{ if (e.key === "Escape") closeConfirm(); }});
      window.addEventListener("pageshow", renderCartBar);
      window.addEventListener("storage", renderCartBar);
      renderCartBar();
    }})();
  </script>
</body>
</html>"""
