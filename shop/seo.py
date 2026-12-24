"""Centralized SEO metadata, canonical/hreflang tags, Open Graph, and JSON-LD builders."""

from __future__ import annotations

import html
import json
from typing import Any


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def build_homepage_seo_head(
    *,
    lang: str = "nl",
    public_base_url: str = "https://vacuumadapter.com",
    path_prefix: str = "",
    seller: dict[str, Any] | None = None,
) -> str:
    """Render complete SSR SEO <head> tags and Schema.org JSON-LD for the homepage."""
    lang = "en" if str(lang).lower() == "en" else "nl"
    origin = public_base_url.rstrip("/")
    prefix = path_prefix.rstrip("/")
    nl_url = f"{origin}{prefix}/"
    en_url = f"{origin}{prefix}/?lang=en"
    canonical = en_url if lang == "en" else nl_url
    og_image = f"{origin}{prefix}/static/blog/vacuum-hose-sizes.jpg"
    logo_url = f"{origin}{prefix}/apple-touch-icon.png"

    s = seller or {}
    company = str(s.get("company_name") or "MeloenCreations")
    support_email = str(s.get("support_email") or "contact@meloencreations.com")

    if lang == "en":
        title = "Custom Vacuum Hose Adapter in PETG (32 mm, 35 mm, Festool D27, Dyson V6) — vacuumadapter.com"
        description = (
            "Design and order a custom vacuum hose adapter to 0.1 mm accuracy in tough industrial PETG. "
            "Fits Festool CLEANTEC D27, Dyson V6, Miele, Kärcher, Bosch, Makita, and 32–35 mm hoses. "
            "From €16.95, dispatched in 2 working days in NL with a 30-day fit guarantee."
        )
        og_alt = "Custom stepped vacuum hose adapter next to corrugated vacuum hoses and a stainless steel caliper"
        product_name = "Custom PETG Vacuum Hose Adapter (Made to Measure)"
        product_desc = (
            "Precision-made custom vacuum hose and dust extraction adapter in impact-resistant PETG (to 75 °C). "
            "Choose Festool CLEANTEC D27, Dyson V6, or custom round diameters from 10 to 120 mm with optional bend angle and stopper ridge."
        )
        faqs = [
            (
                "How do I measure my vacuum hose or power tool port?",
                "Measure the outside diameter of your tool port or wand if our adapter slides over it (inner diameter), or measure the inside bore of your rubber hose cuff if our adapter slides into it (outer diameter). Measure roughly 15 mm back from the rim on tapered fittings.",
            ),
            (
                "Which vacuum brands and sizes are supported?",
                "We offer tested starting presets for Festool CLEANTEC D27 bayonet hoses, Dyson V6 / DC35–DC59 tips, Miele 35 mm, Kärcher WD 35 mm, Bosch/Makita 35 mm, Henry/Numatic 32 mm, and universal 32 mm to 35 mm reducers, plus fully custom sizes from 10 to 120 mm.",
            ),
            (
                "What material are the adapters made of?",
                "All adapters are professionally made to spec in tough industrial PETG (dimensionally stable up to ~75 °C), not brittle PLA, with a 0.2 mm print clearance and 0.8 mm lead-in chamfer for a snug airtight fit.",
            ),
            (
                "What if my custom adapter does not fit?",
                "Every order includes a 30-day fit guarantee: if the delivered adapter deviates from your ordered measurements, we reprint and ship a replacement free of charge. If you mis-measured yourself, we offer a subsidized reprint for €9.95 + €6.95 PostNL shipping.",
            ),
        ]
    else:
        title = "Stofzuigeradapter op maat in PETG (32 mm, 35 mm, Festool D27, Dyson V6) — vacuumadapter.com"
        description = (
            "Stel zelf een stofzuigeradapter op maat samen tot op 0,1 mm nauwkeurig in slagvast PETG. "
            "Voor Festool CLEANTEC D27, Dyson V6, Miele, Kärcher, Bosch, Makita en 32–35 mm slangen. "
            "Vanaf €16,95, binnen 2 werkdagen verzonden via PostNL met 30 dagen pasgarantie."
        )
        og_alt = "Op maat gemaakte zwarte stofzuigeradapter naast verschillende stofzuigerslangen en een stalen schuifmaat"
        product_name = "Stofzuigeradapter op maat (slagvast PETG)"
        product_desc = (
            "Professioneel op maat gemaakte stofzuiger- en stofafzuigadapter in slagvast PETG (vormvast tot ca. 75 °C). "
            "Kies Festool CLEANTEC D27, Dyson V6 of eigen diameters van 10 tot 120 mm met optionele hoek en stopper."
        )
        faqs = [
            (
                "Hoe meet ik mijn stofzuigerslang of machinepoort op?",
                "Meet de buitenkant van uw machinepoort of stang als onze adapter eroverheen schuift (binnendiameter), of meet de binnenmaat van uw rubberen slangmof als onze adapter erin schuift (buitendiameter). Meet bij conische buizen ongeveer 15 mm vanaf de rand.",
            ),
            (
                "Voor welke stofzuigers en gereedschappen past een adapter?",
                "Wij hebben geteste presets voor Festool CLEANTEC D27 bajonetslangen, Dyson V6 / DC35–DC59, Miele 35 mm, Kärcher WD 35 mm, Bosch/Makita 35 mm, Numatic/Henry 32 mm en 32 naar 35 mm verloopstukken, plus volledig eigen maten van 10 tot 120 mm.",
            ),
            (
                "Van welk materiaal worden de adapters gemaakt?",
                "Elke adapter wordt op maat gemaakt in slagvast industrieel PETG (vormvast tot ca. 75 °C, geen bros PLA), standaard voorzien van 0,2 mm printspeling en 0,8 mm inloopfase voor een luchtdichte passing.",
            ),
            (
                "Wat als de op maat gemaakte adapter toch niet past?",
                "Op elke bestelling geldt 30 dagen pasgarantie: wijkt de geleverde maat af van uw invoer, dan maken en verzenden wij gratis opnieuw. Zelf verkeerd opgemeten? Dan bieden wij een herdruk aan voor €9,95 + €6,95 PostNL-verzending.",
            ),
        ]

    graph: dict[str, Any] = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{nl_url}#organization",
                "name": company,
                "url": nl_url,
                "logo": logo_url,
                "email": support_email,
                "address": {
                    "@type": "PostalAddress",
                    "streetAddress": "Loosduinseweg 495a",
                    "postalCode": "2571 AG",
                    "addressLocality": "Den Haag",
                    "addressCountry": "NL",
                },
            },
            {
                "@type": "WebSite",
                "@id": f"{nl_url}#website",
                "url": nl_url,
                "name": "vacuumadapter.com",
                "inLanguage": ["nl", "en"],
                "publisher": {"@id": f"{nl_url}#organization"},
            },
            {
                "@type": "Product",
                "@id": f"{canonical}#product",
                "name": product_name,
                "description": product_desc,
                "image": [
                    og_image,
                    f"{origin}{prefix}/static/guide/cleantec-d27.png",
                    f"{origin}{prefix}/static/guide/slides-over.png",
                ],
                "brand": {"@type": "Brand", "name": company},
                "material": "PETG",
                "offers": {
                    "@type": "AggregateOffer",
                    "priceCurrency": "EUR",
                    "lowPrice": "16.95",
                    "highPrice": "21.95",
                    "offerCount": 2,
                    "availability": "https://schema.org/InStock",
                    "url": canonical,
                    "seller": {"@id": f"{nl_url}#organization"},
                    "shippingDetails": {
                        "@type": "OfferShippingDetails",
                        "shippingRate": {
                            "@type": "MonetaryAmount",
                            "value": "6.95",
                            "currency": "EUR",
                        },
                        "shippingDestination": {
                            "@type": "DefinedRegion",
                            "addressCountry": "NL",
                        },
                        "deliveryTime": {
                            "@type": "ShippingDeliveryTime",
                            "handlingTime": {
                                "@type": "QuantitativeValue",
                                "minValue": 1,
                                "maxValue": 2,
                                "unitCode": "DAY",
                            },
                            "transitTime": {
                                "@type": "QuantitativeValue",
                                "minValue": 1,
                                "maxValue": 2,
                                "unitCode": "DAY",
                            },
                        },
                    },
                    "hasMerchantReturnPolicy": {
                        "@type": "MerchantReturnPolicy",
                        "applicableCountry": "NL",
                        "returnPolicyCategory": "https://schema.org/MerchantReturnNotPermitted",
                        "merchantReturnLink": f"{origin}{prefix}/retour-en-pasgarantie?lang={lang}",
                    },
                },
            },
            {
                "@type": "FAQPage",
                "@id": f"{canonical}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in faqs
                ],
            },
        ],
    }

    safe_json_ld = json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c")
    return "\n".join(
        [
            f"  <title>{_esc(title)}</title>",
            f'  <meta name="description" content="{_esc(description)}">',
            '  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">',
            f'  <link rel="canonical" href="{_esc(canonical)}">',
            f'  <link rel="alternate" hreflang="nl" href="{_esc(nl_url)}">',
            f'  <link rel="alternate" hreflang="en" href="{_esc(en_url)}">',
            f'  <link rel="alternate" hreflang="x-default" href="{_esc(nl_url)}">',
            '  <meta property="og:type" content="website">',
            '  <meta property="og:site_name" content="vacuumadapter.com">',
            f'  <meta property="og:title" content="{_esc(title)}">',
            f'  <meta property="og:description" content="{_esc(description)}">',
            f'  <meta property="og:url" content="{_esc(canonical)}">',
            f'  <meta property="og:image" content="{_esc(og_image)}">',
            '  <meta property="og:image:width" content="1200">',
            '  <meta property="og:image:height" content="675">',
            f'  <meta property="og:image:alt" content="{_esc(og_alt)}">',
            f'  <meta property="og:locale" content="{"en_US" if lang == "en" else "nl_NL"}">',
            f'  <meta property="og:locale:alternate" content="{"nl_NL" if lang == "en" else "en_US"}">',
            '  <meta name="twitter:card" content="summary_large_image">',
            f'  <meta name="twitter:title" content="{_esc(title)}">',
            f'  <meta name="twitter:description" content="{_esc(description)}">',
            f'  <meta name="twitter:image" content="{_esc(og_image)}">',
            f'  <script type="application/ld+json">{safe_json_ld}</script>',
        ]
    )
