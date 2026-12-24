"""Dedicated bilingual (NL / EN) illustrated 6-part Measuring Guide page (/meetgids)."""

from __future__ import annotations

import html
import json
from typing import Any

from shop import chrome, consent
from shop.config import Settings


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


GUIDE_CARDS: dict[str, list[dict[str, Any]]] = {
    "nl": [
        {
            "slug": "slides-over",
            "title": "1. Buitenmaat meten (adapter schuift over uw aansluiting)",
            "steps": [
                "Zet de grote buitenbekken van de schuifmaat haaks op de gladde buitenwand van uw machinepoort of buis.",
                "Druk licht aan zonder zacht kunststof ovaal te knijpen en lees de maat tot op 0,1 mm af.",
                "Vul dit getal in en kies ‘Schuift eroverheen’.",
            ],
            "mistake": "Veelgemaakte fout: meten op een opstaande ribbel of borgnok in plaats van op het gladde cilinderdeel.",
        },
        {
            "slug": "slides-in",
            "title": "2. Binnenmaat meten (adapter schuift in uw slang of mof)",
            "steps": [
                "Steek de smalle bovenbekken van de schuifmaat recht in de slangmof of koker.",
                "Schuif open tot beide bekken het breedste punt van de binnenwand raken.",
                "Vul dit getal in en kies ‘Schuift erin’.",
            ],
            "mistake": "Veelgemaakte fout: een zachte rubberen mof te ver oprekken met de schuifmaat, waardoor de adapter te ruim wordt.",
        },
        {
            "slug": "tapered-port",
            "title": "3. Conische / taps toelopende aansluiting meten",
            "steps": [
                "Veel stofzuigerstangen en schuurmachines lopen licht taps toe (bijv. 34,8 mm aan de rand tot 35,4 mm dieper).",
                "Meet niet op het uiterste randje, maar ongeveer 15 mm vanaf de rand (halverwege de insteekdiepte).",
                "Kies een insteeklengte van 25 tot 30 mm voor voldoende klemvlak.",
            ],
            "mistake": "Veelgemaakte fout: alleen op het smalste puntje aan de voorrand meten, waardoor de adapter na 5 mm vastloopt.",
        },
        {
            "slug": "ruler-fallback",
            "title": "4. Geen schuifmaat bij de hand? Meten met liniaal",
            "steps": [
                "Zet de buis rechtop op een vlakke tafel en leg een stalen liniaal precies door het midden.",
                "Zoek het breedste punt (de echte diameter, niet een koorde ernaast) en kijk recht van bovenaf.",
                "Rond af op 0,5 mm en laat onze automatische printspeling van 0,2 mm aanstaan.",
            ],
            "mistake": "Tip: bij twijfel tussen twee tienden werkt een iets strakkere maat met een stukje tape sneller dan een te ruime passing.",
        },
        {
            "slug": "cleantec-d27",
            "title": "5. Festool CLEANTEC D27 bajonetslang herkennen",
            "steps": [
                "Controleer of het uiteinde van uw Festool-slang een bajonetmof heeft met L-vormige groeven vooraan en een groene draairing.",
                "Een D27 bajonetneus meet ca. 36 mm buitenwerks (D36 is aanzienlijk breder, ca. 44 mm).",
                "Kies de tegel ‘Festool D27’; aan deze kant hoeft u niets te meten.",
            ],
            "mistake": "Let op: past op de Festool D27 bajonetslang, niet op D36 en niet rechtstreeks op een machinepoort.",
        },
        {
            "slug": "dyson-v6",
            "title": "6. Dyson V6 aansluiting herkennen",
            "steps": [
                "Dyson V6 / DC35 / DC45 / DC52 / DC58 / DC59 heeft een gladde ronde tip van 34,1 mm.",
                "Net achter de opening zit een rondlopende groef waar de rode ontgrendelknop in klikt.",
                "Kies de tegel ‘Dyson V6’ en meet alleen de machine- of hulpstukkant.",
            ],
            "mistake": "Let op: nieuwere Dyson-snelsluitingen (V7 en nieuwer) hebben een ander klikmechanisme en passen niet op V6.",
        },
    ],
    "en": [
        {
            "slug": "slides-over",
            "title": "1. Measure outer diameter (adapter slides over your port)",
            "steps": [
                "Place the caliper’s large outer jaws square across the smooth outer wall of your tool port or tube.",
                "Close gently without squashing soft plastic and read to 0.1 mm.",
                "Enter that number and select ‘Slides over it’.",
            ],
            "mistake": "Common mistake: measuring across a raised rib or locking lug instead of the smooth cylindrical barrel.",
        },
        {
            "slug": "slides-in",
            "title": "2. Measure inner bore (adapter slides into your hose)",
            "steps": [
                "Insert the caliper’s smaller upper inside jaws squarely into the hose cuff or socket.",
                "Expand until both jaws touch the widest opposing points of the inner wall.",
                "Enter that number and select ‘Slides into it’.",
            ],
            "mistake": "Common mistake: stretching a soft rubber cuff outward with the jaws, making the ordered adapter too loose.",
        },
        {
            "slug": "tapered-port",
            "title": "3. Measure a tapered port",
            "steps": [
                "Many vacuum wands and sanders taper slightly (for example 34.8 mm at the lip to 35.4 mm further back).",
                "Measure roughly 15 mm back from the rim (midway along engagement), not right on the front bevel.",
                "Keep insertion length at 25 to 30 mm for solid friction grip.",
            ],
            "mistake": "Common mistake: measuring only the narrow front bevel, causing the adapter to jam after 5 mm.",
        },
        {
            "slug": "ruler-fallback",
            "title": "4. No caliper? Measure with a steel ruler",
            "steps": [
                "Stand the tube upright on a flat bench and lay a metal ruler straight across the widest centerline.",
                "Look straight down from above to avoid parallax error and read to the nearest 0.5 mm.",
                "Keep our default 0.2 mm print clearance enabled.",
            ],
            "mistake": "Tip: if caught between two tenths, a snug fit is easier to seat than a loose one.",
        },
        {
            "slug": "cleantec-d27",
            "title": "5. Identifying a Festool CLEANTEC D27 bayonet hose",
            "steps": [
                "Check for recessed L-shaped bayonet channels on the front barrel and a green rotating collar ring.",
                "A D27 bayonet nose measures roughly 36 mm across (D36 is noticeably wider, around 44 mm).",
                "Pick the ‘Festool D27’ tile — nothing to measure on this side.",
            ],
            "mistake": "Note: fits the Festool D27 bayonet hose plug only, not D36 and not directly onto tool ports.",
        },
        {
            "slug": "dyson-v6",
            "title": "6. Identifying a Dyson V6 fitting",
            "steps": [
                "Dyson V6 / DC35 / DC45 / DC52 / DC58 / DC59 uses a smooth 34.1 mm round tip.",
                "Just behind the opening sits a recessed circumferential groove for the red release catch.",
                "Pick the ‘Dyson V6’ tile and measure only the tool or hose end.",
            ],
            "mistake": "Note: newer Dyson quick-release models (V7 and newer) use a different latch and do not fit V6.",
        },
    ],
}

GUIDE_CSS = """
  .guide-hero {
    padding: clamp(36px, 5vw, 64px) var(--gutter);
    border-bottom: var(--rule);
    background: var(--paper);
  }
  .guide-hero h1 {
    margin: 0;
    font: 600 clamp(38px, 4.4vw, 60px)/1.02 var(--font-head);
    letter-spacing: -0.015em;
    max-width: 18ch;
  }
  .guide-hero p {
    margin: 16px 0 0;
    font-size: 20px;
    max-width: 58ch;
    color: var(--ink);
  }
  .guide-hero-actions {
    margin-top: 24px;
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
  }
  .btn-orange {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 54px;
    padding: 0 24px;
    background: var(--orange);
    color: var(--ink);
    border: var(--rule);
    font-weight: 600;
    text-decoration: none;
  }
  .btn-orange:hover { background: #ff7935; color: var(--ink); }
  .btn-ink {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 54px;
    padding: 0 24px;
    background: var(--ink);
    color: var(--paper);
    border: var(--rule);
    font-weight: 600;
    text-decoration: none;
  }
  .btn-ink:hover { color: var(--orange-on-dark); }

  .guide-main {
    padding: clamp(36px, 5vw, 64px) var(--gutter);
  }
  .guide-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 32px;
  }
  .guide-card {
    border: var(--rule);
    background: var(--field);
    display: flex;
    flex-direction: column;
  }
  .guide-card img {
    width: 100%;
    aspect-ratio: 16 / 10;
    object-fit: cover;
    display: block;
    border-bottom: var(--rule);
    background: var(--panel);
  }
  .guide-card-body {
    padding: 20px 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .guide-card h2 {
    margin: 0;
    font: 600 24px/1.18 var(--font-head);
  }
  .guide-card ol {
    margin: 0;
    padding-left: 20px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .guide-mistake {
    margin: 4px 0 0;
    padding: 10px 14px;
    background: var(--panel);
    border-left: 3px solid var(--orange);
    font-size: 15px;
    color: var(--ink);
  }
  @media (max-width: 820px) {
    .guide-grid { grid-template-columns: 1fr; gap: 24px; }
    .guide-hero p { font-size: 18px; }
  }
"""


def render_measuring_guide_page(settings: Settings, raw_lang: str | None = "nl") -> str:
    lang = "en" if str(raw_lang or "").lower() == "en" else "nl"
    nl = lang == "nl"
    base = settings.external_path_prefix
    nl_url = settings.absolute_url("/meetgids?lang=nl")
    en_url = settings.absolute_url("/meetgids?lang=en")
    canonical = en_url if not nl else nl_url
    home_url = settings.absolute_url("/?lang=en" if not nl else "/")
    og_image = settings.absolute_url("/static/guide/slides-over.png")
    cards = GUIDE_CARDS[lang]

    if nl:
        title = "Meetgids met foto’s: stofzuigerslang en machinepoort opmeten — vacuumadapter.com"
        desc = (
            "Stap-voor-stap meetgids met foto’s om uw stofzuigerslang, stang of gereedschapspoort "
            "tot op 0,1 mm nauwkeurig op te meten. Inclusief conische buizen, liniaal, Festool D27 en Dyson V6."
        )
        h1 = "Meetgids met foto’s: tot op 0,1 mm nauwkeurig meten"
        lead = (
            "Meet altijd het onderdeel waar uw adapter op moet passen. "
            "Onze automatische 0,2 mm printspeling en 0,8 mm inloopfase zorgen daarna voor een strakke, luchtdichte passing."
        )
        cta_build = "Stel uw adapter samen"
        cta_combos = "Bekijk merk & model combinaties"
    else:
        title = "Photo measuring guide: measure your vacuum hose & tool port — vacuumadapter.com"
        desc = (
            "Step-by-step illustrated guide to measuring your vacuum hose, wand, or power-tool dust port "
            "to 0.1 mm accuracy. Covers tapered ports, ruler fallback, Festool D27, and Dyson V6."
        )
        h1 = "Photo measuring guide: measure accurately to 0.1 mm"
        lead = (
            "Always measure the part your adapter connects to. "
            "Our automatic 0.2 mm print clearance and 0.8 mm lead-in chamfer ensure a snug, airtight fit."
        )
        cta_build = "Build your adapter"
        cta_combos = "Browse brand & model combinations"

    ld_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "HowTo",
                "@id": canonical,
                "name": h1,
                "description": desc,
                "inLanguage": lang,
                "step": [
                    {
                        "@type": "HowToStep",
                        "name": c["title"],
                        "text": " ".join(c["steps"]),
                        "image": settings.absolute_url(f"/static/guide/{c['slug']}.png"),
                    }
                    for c in cards
                ],
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "vacuumadapter.com", "item": home_url},
                    {"@type": "ListItem", "position": 2, "name": "Meetgids" if nl else "Measuring guide", "item": canonical},
                ],
            },
        ],
    }
    safe_ld = json.dumps(ld_graph, ensure_ascii=False).replace("<", "\\u003c")

    cards_html = []
    for c in cards:
        steps_li = "".join(f"<li>{_esc(st)}</li>" for st in c["steps"])
        cards_html.append(
            f'<article class="guide-card">'
            f'  <img src="{_esc(base)}/static/guide/{_esc(c["slug"])}.png" alt="{_esc(c["title"])}" width="800" height="500" loading="lazy">'
            f'  <div class="guide-card-body">'
            f'    <h2>{_esc(c["title"])}</h2>'
            f'    <ol>{steps_li}</ol>'
            f'    <p class="guide-mistake">{_esc(c["mistake"])}</p>'
            f'  </div>'
            f'</article>'
        )

    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#F1F0EB">
  <title>{_esc(title)}</title>
  <meta name="description" content="{_esc(desc)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <link rel="canonical" href="{_esc(canonical)}">
  <link rel="alternate" hreflang="nl" href="{_esc(nl_url)}">
  <link rel="alternate" hreflang="en" href="{_esc(en_url)}">
  <link rel="alternate" hreflang="x-default" href="{_esc(nl_url)}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="vacuumadapter.com">
  <meta property="og:title" content="{_esc(title)}">
  <meta property="og:description" content="{_esc(desc)}">
  <meta property="og:url" content="{_esc(canonical)}">
  <meta property="og:image" content="{_esc(og_image)}">
  <meta property="og:locale" content="{"nl_NL" if nl else "en_US"}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{_esc(title)}">
  <meta name="twitter:description" content="{_esc(desc)}">
  <meta name="twitter:image" content="{_esc(og_image)}">
  <script type="application/ld+json">{safe_ld}</script>
{chrome.render_font_links(base)}
  <style>{chrome.CHROME_CSS}{GUIDE_CSS}</style>
</head>
<body>
  {chrome.render_site_header(
      settings=settings,
      lang=lang,
      active="meetgids",
      switch_nl_href=f"{base}/meetgids?lang=nl",
      switch_en_href=f"{base}/meetgids?lang=en",
  )}
  <section class="guide-hero">
    <h1>{_esc(h1)}</h1>
    <p>{_esc(lead)}</p>
    <div class="guide-hero-actions">
      <a class="btn-orange" href="{_esc(base)}/{'?lang=en' if not nl else ''}#samenstellen">{_esc(cta_build)}</a>
      <a class="btn-ink" href="{_esc(base)}/adapters?lang={lang}">{_esc(cta_combos)}</a>
    </div>
  </section>
  <main class="guide-main">
    <div class="guide-grid">
      {"".join(cards_html)}
    </div>
  </main>
  {chrome.render_site_footer(settings=settings, lang=lang)}
  {consent.render_consent_widget(base_prefix=base, lang=lang)}
</body>
</html>"""
