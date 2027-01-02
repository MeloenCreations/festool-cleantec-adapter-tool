"""Authoritative domain engine: presets, validation, VAT-inclusive pricing, and URL state.

Mirrors the validated Phase 1 Logic Prototype (#13) and GLOSSARY.md terminology.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import generate

ROOT = Path(__file__).resolve().parents[1]
PRESETS_PATH = ROOT / "presets.json"

# Phase 1 pricing constants in integer EUR cents (incl. 21% BTW)
PRICE_STRAIGHT_CENTS = 1695
PRICE_COMPLEX_CENTS = 2195  # bend (angle != 0), flush edge, or stopper
PRICE_EXTRA_IDENTICAL_CENTS = 1195
REPRINT_CUSTOMER_ERROR_CENTS = 995
VAT_RATE_PERCENT = 21

# Shop UI validation bounds (from Developer Brief Section 5)
DIAMETER_MIN = 10.0
DIAMETER_MAX = 120.0
LENGTH_MIN = 15.0
LENGTH_MAX = 60.0
WALL_MIN = 2.0
WALL_MAX = 4.0
WALL_WARN_BELOW = 2.4
ALLOWANCE_MIN = 0.0
ALLOWANCE_MAX = 0.6
ANGLE_MIN = -90.0
ANGLE_MAX = 90.0
STOPPER_LENGTH_MIN = 1.0
STOPPER_LENGTH_MAX = 40.0
STOPPER_HEIGHT_MIN = 0.5
STOPPER_HEIGHT_MAX = 20.0
QUANTITY_MIN = 1
QUANTITY_MAX = 20
MAX_CART_ITEMS = 20

# Countries the shop ships to, with rate, free-shipping threshold and postcode format.
# web/page.template.html reads the same file, so a new country only needs an entry there.
SHIPPING_COUNTRIES: dict[str, dict[str, Any]] = json.loads(generate.SHIPPING_PATH.read_text(encoding="utf-8"))
HOME_COUNTRY = "NL"
US_STATES = frozenset(SHIPPING_COUNTRIES["US"]["states"])
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

PRESET_ALIASES = {
    "henry-32": "henry-numatic-32",
}

LEGAL_COPY = {
    "nl": {
        "trademark": (
            "Compatibel onderdeel. Geen officieel Festool-, Dyson-, Miele-, Numatic-, "
            "Kärcher-, Bosch-, Makita-, Philips- of Shark-product."
        ),
        "safety": (
            "Alleen voor stofafzuiging en stofzuigen. Niet voor perslucht, gas, "
            "drinkwater of hete uitlaatgassen."
        ),
        "reprint": (
            "Pasgarantie: wijkt de geleverde adapter af van uw ingevoerde maat (gemeten bij ontvangst), "
            "dan printen en verzenden wij gratis opnieuw. Verkeerd opgemeten? Herdruk voor €9,95 + verzendkosten "
            "na bevestiging van de nieuwe maat."
        ),
        "maatwerk": (
            "Maatwerk: deze adapter wordt speciaal op uw ingevoerde maten in PETG geprint. "
            "Daarom geldt het wettelijke 14-dagen herroepingsrecht niet; in plaats daarvan geldt "
            "onze duidelijke pasgarantie hierboven."
        ),
        "lead_time": "Op bestelling professioneel geprint in slagvast PETG en verzonden via PostNL.",
    },
    "en": {
        "trademark": (
            "Compatible part. Not an official Festool, Dyson, Miele, Numatic, Kärcher, "
            "Bosch, Makita, Philips, or Shark product."
        ),
        "safety": (
            "Suction and dust extraction only. Not compressed air, gas, drinking water, "
            "or hot exhaust."
        ),
        "reprint": (
            "Fit guarantee: if the delivered part does not match your entered size (measured on receipt), "
            "we reprint and ship free of charge. Wrong customer measurement? Reprint for €9.95 + shipping "
            "once you confirm the new measurement."
        ),
        "maatwerk": (
            "Custom-made part: this adapter is 3D-printed in PETG to your exact measurements. "
            "The statutory 14-day return right does not apply to custom-sized items; our fit-reprint "
            "guarantee above applies instead."
        ),
        "lead_time": "Professionally made to order in industrial PETG and shipped via PostNL.",
    },
}


def load_presets_data(path: Path = PRESETS_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def list_presets(path: Path = PRESETS_PATH) -> list[dict[str, Any]]:
    return load_presets_data(path)["presets"]


def get_preset(preset_id: str | None, path: Path = PRESETS_PATH) -> dict[str, Any] | None:
    if not preset_id:
        return None
    canonical = PRESET_ALIASES.get(preset_id, preset_id)
    for preset in list_presets(path):
        if preset["id"] == canonical:
            return preset
    return None


@dataclass(frozen=True)
class Configuration:
    top_style: str = "tube"  # "cleantec" | "dyson" | "tube"
    top_diameter: float | None = 35.0
    top_measurement: str = "inner"  # "inner" (slides over) | "outer" (slides in)
    top_length: float = 30.0
    bottom_diameter: float | None = 32.0
    bottom_measurement: str = "outer"
    bottom_length: float = 30.0
    wall_thickness: float = 2.5
    optimize: bool = True
    print_allowance: float = 0.2
    alignment: str = "center"  # "center" | "edge"
    angle: float = 0.0
    stopper_side: str = "none"  # "none" | "inside" | "outside" | "both"
    stopper_length: float = 4.0
    stopper_height: float = 2.0
    lead_in_chamfer: float = generate.LEAD_IN_CHAMFER
    preset_id: str | None = "tube-32-to-35"
    lang: str = "nl"  # "nl" | "en"
    bottom_brand: str = ""
    bottom_model: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PriceBreakdown:
    tier: str  # "straight" | "complex"
    quantity: int
    first_unit_cents: int
    extra_units: int
    extra_unit_cents: int
    extra_total_cents: int
    subtotal_cents: int
    shipping_cents: int
    free_shipping: bool
    remaining_for_free_shipping_cents: int
    total_cents: int
    vat_cents: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationResult:
    valid: bool
    errors: list[str]
    warnings: list[str]
    customized: bool
    preset_id: str | None
    tube_id_mm: float | None
    tube_od_mm: float | None
    top_id_mm: float | None
    top_od_mm: float | None
    chamfer_mm: float
    pricing: PriceBreakdown
    url_query: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["pricing"] = self.pricing.to_dict()
        return data


def _t(lang: str, nl: str, en: str) -> str:
    return en if lang == "en" else nl


def _opt_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _num_or(value: Any, default: float) -> float:
    parsed = _opt_float(value)
    return default if parsed is None else parsed


def config_from_preset(preset_id: str, lang: str = "nl", path: Path = PRESETS_PATH) -> Configuration:
    preset = get_preset(preset_id, path)
    if preset is None:
        raise ValueError(f"Unknown preset: {preset_id}")
    d = preset["defaults"]
    return Configuration(
        top_style=d["top_style"],
        top_diameter=d.get("top_diameter", 35.0 if d["top_style"] == "tube" else None),
        top_measurement=d.get("top_measurement", "inner"),
        top_length=float(d.get("top_length", 30.0)),
        bottom_diameter=d.get("bottom_diameter"),
        bottom_measurement=d.get("bottom_measurement", "inner"),
        bottom_length=float(d.get("bottom_length", 30.0)),
        wall_thickness=float(d.get("wall_thickness", 3.0)),
        optimize=bool(d.get("optimize", True)),
        print_allowance=float(d.get("print_allowance", 0.2)),
        alignment=d.get("alignment", "center"),
        angle=float(d.get("angle", 0.0)),
        stopper_side=d.get("stopper_side", "none"),
        stopper_length=float(d.get("stopper_length", 4.0)),
        stopper_height=float(d.get("stopper_height", 2.0)),
        lead_in_chamfer=generate.LEAD_IN_CHAMFER,
        preset_id=preset["id"],
        lang="en" if lang == "en" else "nl",
    )


def config_from_dict(payload: dict[str, Any], path: Path = PRESETS_PATH) -> Configuration:
    lang = "en" if str(payload.get("lang", "nl")).lower() == "en" else "nl"
    raw_preset = payload.get("preset_id") or payload.get("preset")
    preset = get_preset(str(raw_preset), path) if raw_preset else None
    base = config_from_preset(preset["id"], lang=lang, path=path) if preset else Configuration(preset_id=None, lang=lang)

    def pick_opt(key: str, default: float | None) -> float | None:
        if key not in payload:
            return default
        return _opt_float(payload[key])

    top_style = str(payload.get("top_style", base.top_style))
    return Configuration(
        top_style=top_style,
        top_diameter=pick_opt("top_diameter", base.top_diameter),
        top_measurement=str(payload.get("top_measurement", base.top_measurement)),
        top_length=_num_or(payload.get("top_length"), base.top_length),
        bottom_diameter=pick_opt("bottom_diameter", base.bottom_diameter),
        bottom_measurement=str(payload.get("bottom_measurement", base.bottom_measurement)),
        bottom_length=_num_or(payload.get("bottom_length"), base.bottom_length),
        wall_thickness=_num_or(payload.get("wall_thickness"), base.wall_thickness),
        optimize=bool(payload["optimize"]) if "optimize" in payload else base.optimize,
        print_allowance=_num_or(payload.get("print_allowance"), base.print_allowance),
        alignment=str(payload.get("alignment", base.alignment)),
        angle=_num_or(payload.get("angle"), base.angle),
        stopper_side=str(payload.get("stopper_side", base.stopper_side)),
        stopper_length=_num_or(payload.get("stopper_length"), base.stopper_length),
        stopper_height=_num_or(payload.get("stopper_height"), base.stopper_height),
        lead_in_chamfer=_num_or(payload.get("lead_in_chamfer"), base.lead_in_chamfer),
        preset_id=preset["id"] if preset else None,
        lang=lang,
        bottom_brand=str(payload.get("bottom_brand") or payload.get("brand") or "").strip()[:60],
        bottom_model=str(payload.get("bottom_model") or payload.get("model") or "").strip()[:60],
    )


def is_customized(config: Configuration, path: Path = PRESETS_PATH) -> bool:
    if not config.preset_id:
        return True
    preset = get_preset(config.preset_id, path)
    if preset is None:
        return True
    expected = config_from_preset(preset["id"], lang=config.lang, path=path)
    fields = [
        "top_style",
        "bottom_diameter",
        "bottom_measurement",
        "bottom_length",
        "wall_thickness",
        "optimize",
        "print_allowance",
        "alignment",
        "angle",
        "stopper_side",
        "stopper_length",
        "stopper_height",
    ]
    if config.top_style == "tube" or expected.top_style == "tube":
        fields.extend(["top_diameter", "top_measurement", "top_length"])
    for field in fields:
        a = getattr(config, field)
        b = getattr(expected, field)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            if abs(float(a) - float(b)) > 1e-6:
                return True
        elif a != b:
            return True
    return False


def country_name(code: str | None, lang: str = "nl", *, in_sentence: bool = False) -> str:
    """Country name for display; in_sentence gives "the Netherlands" in English."""
    code = code or HOME_COUNTRY
    entry = SHIPPING_COUNTRIES.get(code)
    if entry is None:  # an old order to a country the shop no longer ships to
        return code
    name = entry["name"]["en" if lang == "en" else "nl"]
    if in_sentence and code in ("NL", "GB", "US"):
        return f"the {name}" if lang == "en" else name if code == "NL" else ("het " if code == "GB" else "de ") + name
    return name


EU_COUNTRY_COUNT = 27


def open_countries() -> dict[str, dict[str, Any]]:
    """Countries that can be ordered to now. Set "paused" in shipping.json to close one."""
    return {code: rate for code, rate in SHIPPING_COUNTRIES.items() if not rate.get("paused")}


def shipping_area(lang: str = "nl") -> str:
    """All shipping countries as running text, e.g. "Nederland, België en Duitsland" or "alle EU-landen"."""
    countries = open_countries()
    names = [country_name(code, lang, in_sentence=True) for code in countries]
    if sum(bool(rate.get("eu")) for rate in countries.values()) == EU_COUNTRY_COUNT:
        others = [country_name(code, lang, in_sentence=True) for code, rate in countries.items() if not rate.get("eu")]
        names = [_t(lang, "alle EU-landen", "all EU countries"), *others]
    return join_names(names, lang)


def join_names(names: list[str], lang: str = "nl") -> str:
    return f" {_t(lang, 'en', 'and')} ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def shipping_for(subtotal_cents: int, country: str = HOME_COUNTRY) -> tuple[int, int]:
    """Return (shipping_cents, remaining_for_free_shipping_cents) for an adapter subtotal."""
    rate = SHIPPING_COUNTRIES[country]
    if rate["free_from_cents"] is None:
        return rate["shipping_cents"], 0
    remaining = max(0, rate["free_from_cents"] - subtotal_cents)
    return (rate["shipping_cents"] if remaining else 0), remaining


def vat_percent(country: str = HOME_COUNTRY) -> int:
    """Dutch VAT within the EU, UK VAT for the United Kingdom, none for the United States."""
    return SHIPPING_COUNTRIES.get(country, {}).get("vat_percent", VAT_RATE_PERCENT)


def extract_vat_cents(gross_cents: int, country: str = HOME_COUNTRY) -> int:
    rate = vat_percent(country)
    return int(round(gross_cents * rate / (100 + rate)))


def vat_note(country: str, lang: str = "nl", vat_cents: int | None = None) -> str:
    """What a total includes, e.g. "incl. 21% btw: €4,15" (the amount is optional)."""
    rate = vat_percent(country)
    if rate == 0:
        return _t(lang, "incl. invoerrechten, geen btw", "import duties included, no VAT")
    label = _t(lang, f"incl. {rate}% {'Britse ' if country == 'GB' else ''}btw", f"incl. {rate}% {'UK ' if country == 'GB' else ''}VAT")
    return label if vat_cents is None else f"{label}: {format_eur(vat_cents, lang)}"


def address_lines(order: dict[str, Any], lang: str = "nl") -> list[str]:
    """Street line, city line and country of an order, in the order the destination country uses."""
    rate = SHIPPING_COUNTRIES.get(order["country"], {})
    street, number = order["street"], order["house_number"]
    city = f"{order['postal_code']} {order['city']}"
    if order["state"]:
        city = f"{order['city']}, {order['state']} {order['postal_code']}"
    return [
        f"{number} {street}" if rate.get("number_first") else f"{street} {number}",
        city,
        country_name(order["country"], lang),
    ]


def calculate_pricing(config: Configuration, quantity: int = 1) -> PriceBreakdown:
    qty = max(QUANTITY_MIN, min(QUANTITY_MAX, int(quantity)))
    is_complex = (
        abs(config.angle) > 1e-6
        or config.alignment == "edge"
        or config.stopper_side != "none"
    )
    first_unit = PRICE_COMPLEX_CENTS if is_complex else PRICE_STRAIGHT_CENTS
    extra_units = max(0, qty - 1)
    extra_total = extra_units * PRICE_EXTRA_IDENTICAL_CENTS
    subtotal = first_unit + extra_total
    shipping, remaining = shipping_for(subtotal)
    free_shipping = remaining == 0
    total = subtotal + shipping
    return PriceBreakdown(
        tier="complex" if is_complex else "straight",
        quantity=qty,
        first_unit_cents=first_unit,
        extra_units=extra_units,
        extra_unit_cents=PRICE_EXTRA_IDENTICAL_CENTS,
        extra_total_cents=extra_total,
        subtotal_cents=subtotal,
        shipping_cents=shipping,
        free_shipping=free_shipping,
        remaining_for_free_shipping_cents=remaining,
        total_cents=total,
        vat_cents=extract_vat_cents(total),
    )


def artifact_stem(order_id: str, item_index: int = 1, item_count: int = 1) -> str:
    """Return filename stem for an order item (backwards-compatible for 1-item orders)."""
    if item_count <= 1:
        return order_id
    return f"{order_id}-{int(item_index)}"


def order_items(order: dict[str, Any]) -> list[dict[str, Any]]:
    """Return a normalized non-empty list of line-item dicts for any order (legacy or cart)."""
    raw_items = order.get("items")
    if isinstance(raw_items, list) and raw_items:
        return raw_items
    return [
        {
            "item_index": 1,
            "preset_id": order.get("preset_id"),
            "customized": bool(order.get("customized", False)),
            "config": order["config"],
            "config_url": order.get("config_url", ""),
            "material": order.get("material", "PETG"),
            "quantity": int(order.get("quantity", 1)),
            "unit_price_cents": int(order.get("unit_price_cents", order.get("subtotal_cents", 0))),
            "subtotal_cents": int(order.get("subtotal_cents", 0)),
            "render_status": order.get("render_status", "none"),
        }
    ]


@dataclass(frozen=True)
class CartEvaluation:
    valid: bool
    errors: list[str]
    warnings: list[str]
    item_dicts: list[dict[str, Any]]
    item_count: int
    total_quantity: int
    subtotal_cents: int
    shipping_cents: int
    free_shipping: bool
    remaining_for_free_shipping_cents: int
    total_cents: int
    vat_cents: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "items": self.item_dicts,
            "item_count": self.item_count,
            "total_quantity": self.total_quantity,
            "pricing": {
                "subtotal_cents": self.subtotal_cents,
                "shipping_cents": self.shipping_cents,
                "free_shipping": self.free_shipping,
                "remaining_for_free_shipping_cents": self.remaining_for_free_shipping_cents,
                "total_cents": self.total_cents,
                "vat_cents": self.vat_cents,
            },
        }


def evaluate_cart(
    items: list[tuple[Configuration, int]],
    *,
    lang: str = "nl",
    country: str = HOME_COUNTRY,
    path: Path = PRESETS_PATH,
) -> CartEvaluation:
    """Validate and price a multi-adapter shopping cart.

    Pricing rule:
    - Each distinct adapter line item is priced independently: 1st unit €16.95 (straight) or
      €21.95 (complex), plus €11.95 per additional identical copy of that line item.
    - All line items share one shipping rate, free from a combined subtotal; both depend on the
      destination country (shipping.json).
    """
    errors: list[str] = []
    warnings: list[str] = []
    item_dicts: list[dict[str, Any]] = []

    if not items:
        errors.append(_t(lang, "Uw winkelwagen is leeg.", "Your shopping cart is empty."))
    elif len(items) > MAX_CART_ITEMS:
        errors.append(
            _t(
                lang,
                f"Maximaal {MAX_CART_ITEMS} verschillende adapters per bestelling.",
                f"Maximum {MAX_CART_ITEMS} different adapters per order.",
            )
        )

    subtotal_cents = 0
    total_quantity = 0
    multi = len(items) > 1
    for idx, (cfg, raw_qty) in enumerate(items, start=1):
        ev = evaluate(cfg, quantity=raw_qty, path=path)
        prefix = f"Adapter #{idx}: " if multi else ""
        for err in ev.errors:
            errors.append(f"{prefix}{err}")
        for warn in ev.warnings:
            warnings.append(f"{prefix}{warn}")
        p = ev.pricing
        subtotal_cents += p.subtotal_cents
        total_quantity += p.quantity
        item_dicts.append(
            {
                "item_index": idx,
                "preset_id": ev.preset_id,
                "customized": ev.customized,
                "config": cfg.to_dict(),
                "config_url": ev.url_query,
                "material": "PETG",
                "quantity": p.quantity,
                "tier": p.tier,
                "unit_price_cents": p.first_unit_cents,
                "extra_unit_cents": p.extra_unit_cents,
                "subtotal_cents": p.subtotal_cents,
                "render_status": "none",
            }
        )

    shipping_cents, remaining = shipping_for(subtotal_cents, country)
    if subtotal_cents == 0:
        shipping_cents = 0
    free_shipping = subtotal_cents > 0 and shipping_cents == 0
    max_subtotal = SHIPPING_COUNTRIES[country].get("max_subtotal_cents")
    if max_subtotal and subtotal_cents > max_subtotal:
        land, amount = country_name(country, lang, in_sentence=True), format_eur(max_subtotal, lang)
        errors.append(
            _t(
                lang,
                f"Naar {land} verzenden wij tot {amount} aan adapters per bestelling. Neem contact op voor een grotere bestelling.",
                f"We ship up to {amount} of adapters per order to {land}. Contact us for a larger order.",
            )
        )
    total_cents = subtotal_cents + shipping_cents
    return CartEvaluation(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        item_dicts=item_dicts,
        item_count=len(item_dicts),
        total_quantity=total_quantity,
        subtotal_cents=subtotal_cents,
        shipping_cents=shipping_cents,
        free_shipping=free_shipping,
        remaining_for_free_shipping_cents=remaining,
        total_cents=total_cents,
        vat_cents=extract_vat_cents(total_cents, country),
    )


def calculate_reprint_pricing(order_type: str, country: str = HOME_COUNTRY) -> tuple[int, int, int, int]:
    """Return (subtotal_cents, shipping_cents, total_cents, vat_cents) for a reprint."""
    if order_type == "reprint_fit_error":
        return 0, 0, 0, 0
    if order_type == "reprint_measurement_error":
        subtotal = REPRINT_CUSTOMER_ERROR_CENTS
        shipping = SHIPPING_COUNTRIES[country]["shipping_cents"]
        total = subtotal + shipping
        return subtotal, shipping, total, extract_vat_cents(total, country)
    raise ValueError(f"Unsupported reprint order_type: {order_type}")


def to_query_string(config: Configuration, quantity: int = 1) -> str:
    params: list[tuple[str, str]] = [("lang", "en" if config.lang == "en" else "nl")]
    if config.preset_id:
        params.append(("preset", config.preset_id))
    params.append(("top", config.top_style))
    if config.top_style == "tube":
        if config.top_diameter is not None:
            params.append(("td", generate.fmt(config.top_diameter)))
        params.append(("ts", config.top_measurement))
        params.append(("tl", generate.fmt(config.top_length)))
    if config.bottom_diameter is not None:
        params.append(("bd", generate.fmt(config.bottom_diameter)))
    params.append(("bs", config.bottom_measurement))
    params.append(("bl", generate.fmt(config.bottom_length)))
    params.append(("wall", generate.fmt(config.wall_thickness)))
    params.append(("opt", "1" if config.optimize else "0"))
    params.append(("allow", generate.fmt(config.print_allowance)))
    params.append(("align", config.alignment))
    params.append(("angle", generate.fmt(config.angle)))
    params.append(("stop", config.stopper_side))
    if config.stopper_side != "none":
        params.append(("sl", generate.fmt(config.stopper_length)))
        params.append(("sh", generate.fmt(config.stopper_height)))
    if quantity > 1:
        params.append(("qty", str(int(quantity))))
    if config.bottom_brand:
        params.append(("brand", config.bottom_brand))
    if config.bottom_model:
        params.append(("model", config.bottom_model))
    return "?" + urlencode(params)


def from_query_string(query: str, default_lang: str = "nl", path: Path = PRESETS_PATH) -> tuple[Configuration, int]:
    qs = query[1:] if query.startswith("?") else query
    parsed = parse_qs(qs, keep_blank_values=False)

    def first(key: str) -> str | None:
        vals = parsed.get(key)
        return vals[0] if vals else None

    lang_raw = first("lang")
    lang = "en" if lang_raw == "en" else ("nl" if lang_raw == "nl" else default_lang)

    preset_raw = first("preset")
    preset = get_preset(preset_raw, path) if preset_raw else None
    base = config_from_preset(preset["id"], lang=lang, path=path) if preset else Configuration(preset_id=None, lang=lang)

    top_style = first("top")
    if top_style not in generate.TOP_STYLES:
        top_style = base.top_style

    td = _opt_float(first("td"))
    ts = first("ts")
    tl = _opt_float(first("tl"))

    # Support shorthand aliases from the brief (?preset=henry-32&bottom=32.4&side=inner)
    bd = _opt_float(first("bd"))
    if bd is None:
        bd = _opt_float(first("bottom"))
    bs = first("bs") or first("side")
    bl = _opt_float(first("bl"))

    wall = _opt_float(first("wall"))
    opt_raw = first("opt")
    allow = _opt_float(first("allow"))
    align = first("align")
    angle = _opt_float(first("angle"))
    stop = first("stop")
    sl = _opt_float(first("sl"))
    sh = _opt_float(first("sh"))
    qty_raw = _opt_float(first("qty"))
    qty = max(QUANTITY_MIN, min(QUANTITY_MAX, int(qty_raw))) if qty_raw is not None else 1

    cfg = Configuration(
        top_style=top_style,
        top_diameter=td if td is not None else base.top_diameter,
        top_measurement=ts if ts in ("inner", "outer") else base.top_measurement,
        top_length=tl if tl is not None else base.top_length,
        bottom_diameter=bd if bd is not None else base.bottom_diameter,
        bottom_measurement=bs if bs in ("inner", "outer") else base.bottom_measurement,
        bottom_length=bl if bl is not None else base.bottom_length,
        wall_thickness=wall if wall is not None else base.wall_thickness,
        optimize=(opt_raw != "0") if opt_raw is not None else base.optimize,
        print_allowance=allow if allow is not None else base.print_allowance,
        alignment=align if align in ("center", "edge") else base.alignment,
        angle=angle if angle is not None else base.angle,
        stopper_side=stop if stop in generate.STOPPER_SIDES else base.stopper_side,
        stopper_length=sl if sl is not None else base.stopper_length,
        stopper_height=sh if sh is not None else base.stopper_height,
        lead_in_chamfer=base.lead_in_chamfer,
        preset_id=preset["id"] if preset else None,
        lang=lang,
        bottom_brand=(first("brand") or "").strip()[:60],
        bottom_model=(first("model") or "").strip()[:60],
    )
    return cfg, qty


def evaluate(config: Configuration, quantity: int = 1, path: Path = PRESETS_PATH) -> EvaluationResult:
    lang = config.lang
    errors: list[str] = []
    warnings: list[str] = []

    if config.top_style not in generate.TOP_STYLES:
        errors.append(_t(lang, "Ongeldige aansluiting boven.", "Invalid top connector."))
    if config.bottom_measurement not in ("inner", "outer"):
        errors.append(_t(lang, "Kies binnen- of buitendiameter onder.", "Choose inner or outer diameter for the bottom end."))
    if config.top_style == "tube" and config.top_measurement not in ("inner", "outer"):
        errors.append(_t(lang, "Kies binnen- of buitendiameter boven.", "Choose inner or outer diameter for the top end."))
    if config.alignment not in ("center", "edge"):
        errors.append(_t(lang, "Kies gecentreerd of langs één rand.", "Choose centered or flush edge alignment."))
    if config.stopper_side not in generate.STOPPER_SIDES:
        errors.append(_t(lang, "Ongeldige stopper-positie.", "Invalid stopper placement."))

    if config.top_style == "tube" and config.top_diameter is None:
        errors.append(_t(lang, "Vul de gemeten bovendiameter in (in mm).", "Enter the measured top diameter (in mm)."))
    if config.bottom_diameter is None:
        errors.append(_t(lang, "Vul de gemeten onderdiameter in (in mm).", "Enter the measured bottom diameter (in mm)."))

    if config.bottom_diameter is not None and not (DIAMETER_MIN <= config.bottom_diameter <= DIAMETER_MAX):
        errors.append(_t(lang, "Onderdiameter moet tussen 10 en 120 mm liggen.", "Bottom diameter must be between 10 and 120 mm."))
    if config.top_style == "tube" and config.top_diameter is not None and not (DIAMETER_MIN <= config.top_diameter <= DIAMETER_MAX):
        errors.append(_t(lang, "Bovendiameter moet tussen 10 en 120 mm liggen.", "Top diameter must be between 10 and 120 mm."))
    if not (LENGTH_MIN <= config.bottom_length <= LENGTH_MAX):
        errors.append(_t(lang, "Buislengte onder moet tussen 15 en 60 mm liggen.", "Bottom tube length must be between 15 and 60 mm."))
    if config.top_style == "tube" and not (LENGTH_MIN <= config.top_length <= LENGTH_MAX):
        errors.append(_t(lang, "Buislengte boven moet tussen 15 en 60 mm liggen.", "Top tube length must be between 15 and 60 mm."))
    if not (WALL_MIN <= config.wall_thickness <= WALL_MAX):
        errors.append(_t(lang, "Wanddikte moet tussen 2,0 en 4,0 mm liggen.", "Wall thickness must be between 2.0 and 4.0 mm."))
    elif config.wall_thickness < WALL_WARN_BELOW:
        warnings.append(
            _t(
                lang,
                "Sterktewaarschuwing: wanddikte onder 2,4 mm is minder sterk bij zijdelingse belasting.",
                "Strength warning: wall thickness below 2.4 mm reduces strength under side load.",
            )
        )
    if config.optimize and not (ALLOWANCE_MIN <= config.print_allowance <= ALLOWANCE_MAX):
        errors.append(_t(lang, "Printspeling moet tussen 0,0 en 0,6 mm liggen.", "Print allowance must be between 0.0 and 0.6 mm."))
    if not (ANGLE_MIN <= config.angle <= ANGLE_MAX):
        errors.append(_t(lang, "Hoek moet tussen −90° en 90° liggen.", "Angle must be between −90° and 90°."))
    if config.stopper_side != "none":
        if not (STOPPER_LENGTH_MIN <= config.stopper_length <= STOPPER_LENGTH_MAX):
            errors.append(_t(lang, "Stopperlengte moet tussen 1 en 40 mm liggen.", "Stopper length must be between 1 and 40 mm."))
        if not (STOPPER_HEIGHT_MIN <= config.stopper_height <= STOPPER_HEIGHT_MAX):
            errors.append(_t(lang, "Stopperhoogte moet tussen 0,5 en 20 mm liggen.", "Stopper height must be between 0.5 and 20 mm."))

    tube_id = tube_od = top_id = top_od = None
    if not errors:
        try:
            tube_id, tube_od, top_od, top_id, _ = generate.validate(
                diameter=float(config.bottom_diameter),
                measurement=config.bottom_measurement,
                length=config.bottom_length,
                thickness=config.wall_thickness,
                alignment=config.alignment,
                angle=config.angle,
                optimize=config.optimize,
                top_style=config.top_style,
                top_diameter=float(config.top_diameter if config.top_diameter is not None else 28.0),
                top_measurement=config.top_measurement,
                top_length=config.top_length,
                stopper_side=config.stopper_side,
                stopper_length=config.stopper_length,
                stopper_height=config.stopper_height,
                print_allowance=config.print_allowance,
                lead_in_chamfer=config.lead_in_chamfer,
            )
        except ValueError as exc:
            msg = str(exc)
            if "Inside stopper closes" in msg:
                errors.append(_t(lang, "De binnenstopper sluit de luchtdoorlaat af. Verklein de stopperhoogte.", msg))
            elif "airflow" in msg:
                errors.append(_t(lang, "Wanddikte laat geen luchtdoorlaat over. Verklein de wanddikte of vergroot de diameter.", msg))
            else:
                errors.append(msg)

    chamfer_mm = round(min(max(0.0, config.lead_in_chamfer), max(0.0, config.wall_thickness) / 3.0), 3)
    pricing = calculate_pricing(config, quantity=quantity)
    customized = is_customized(config, path=path)
    return EvaluationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        customized=customized,
        preset_id=config.preset_id,
        tube_id_mm=round(tube_id, 3) if tube_id is not None else None,
        tube_od_mm=round(tube_od, 3) if tube_od is not None else None,
        top_id_mm=round(top_id, 3) if top_id is not None else None,
        top_od_mm=round(top_od, 3) if top_od is not None else None,
        chamfer_mm=chamfer_mm,
        pricing=pricing,
        url_query=to_query_string(config, quantity=pricing.quantity),
    )


_TOP_PRESET_ENGRAVE_PREFIX: dict[str, str] = {
    "henry-numatic-32": "HENRY",
    "miele-35-plain": "MIELE",
    "philips-32-or-35": "PHILIPS",
    "karcher-wd-mv-dn35": "KARCHER",
    "makita-sander-cuff": "MAKITA",
}

_BRAND_SHORT_MAP: dict[str, str] = {
    "bosch professional": "BOSCH",
    "bosch blauw": "BOSCH",
    "bosch green": "BOSCH",
    "festool": "FESTOOL",
    "makita": "MAKITA",
    "dewalt": "DEWALT",
    "metabo": "METABO",
    "mirka": "MIRKA",
    "milwaukee": "MILWAUKEE",
    "numatic": "NUMATIC",
    "karcher": "KARCHER",
    "kärcher": "KARCHER",
}


def build_end_labels(config: Configuration) -> tuple[str, str]:
    """Return clean uppercase (top_label, bottom_label) strings to deboss onto the STL sides."""
    if config.top_style == "cleantec":
        top_lbl = "FESTOOL D27"
    elif config.top_style == "dyson":
        top_lbl = "DYSON V6"
    else:
        top_dim = _fmt_dim_token(config.top_diameter if config.top_diameter is not None else 28.0)
        prefix = _TOP_PRESET_ENGRAVE_PREFIX.get(config.preset_id or "", "")
        top_lbl = f"{prefix} {top_dim}" if prefix else top_dim

    raw_brand = (config.bottom_brand or "").strip()
    raw_model = (config.bottom_model or "").strip()
    if raw_brand or raw_model:
        short_brand = _BRAND_SHORT_MAP.get(raw_brand.lower(), raw_brand)
        b_clean = generate.sanitize_scad_label(short_brand, max_len=16).upper()
        m_clean = generate.sanitize_scad_label(raw_model, max_len=16).upper()
        if b_clean and m_clean:
            if m_clean.startswith(b_clean):
                cand = m_clean
            else:
                cand = f"{b_clean} {m_clean}"
        else:
            cand = m_clean or b_clean
        bottom_lbl = cand[:18].strip()
    else:
        bottom_lbl = _fmt_dim_token(config.bottom_diameter)

    return (
        generate.sanitize_scad_label(top_lbl, max_len=18),
        generate.sanitize_scad_label(bottom_lbl, max_len=18),
    )


def render_scad_source(config: Configuration) -> str:
    """Produce the OpenSCAD source for a validated Configuration."""
    result = evaluate(config)
    if not result.valid:
        raise ValueError("; ".join(result.errors))
    top_label, bottom_label = build_end_labels(config)
    return generate.substitute(
        generate.load_template(),
        diameter=float(config.bottom_diameter),
        measurement=config.bottom_measurement,
        length=config.bottom_length,
        thickness=config.wall_thickness,
        alignment=config.alignment,
        angle=config.angle,
        optimize=config.optimize,
        top_style=config.top_style,
        top_diameter=float(config.top_diameter if config.top_diameter is not None else 28.0),
        top_measurement=config.top_measurement,
        top_length=config.top_length,
        stopper_side=config.stopper_side,
        stopper_length=config.stopper_length,
        stopper_height=config.stopper_height,
        print_allowance=config.print_allowance,
        lead_in_chamfer=config.lead_in_chamfer,
        top_label=top_label,
        bottom_label=bottom_label,
    )


def scad_cache_key(config: Configuration) -> str:
    """Deterministic SHA-256 key over geometry-affecting parameters and engraved labels."""
    top_label, bottom_label = build_end_labels(config)
    geom = {
        "top_style": config.top_style,
        "top_diameter": config.top_diameter if config.top_style == "tube" else None,
        "top_measurement": config.top_measurement if config.top_style == "tube" else None,
        "top_length": config.top_length if config.top_style == "tube" else None,
        "bottom_diameter": config.bottom_diameter,
        "bottom_measurement": config.bottom_measurement,
        "bottom_length": config.bottom_length,
        "wall_thickness": config.wall_thickness,
        "optimize": config.optimize,
        "print_allowance": config.print_allowance if config.optimize else 0.0,
        "alignment": config.alignment,
        "angle": config.angle,
        "stopper_side": config.stopper_side,
        "stopper_length": config.stopper_length if config.stopper_side != "none" else 0.0,
        "stopper_height": config.stopper_height if config.stopper_side != "none" else 0.0,
        "lead_in_chamfer": config.lead_in_chamfer,
        "top_label": top_label,
        "bottom_label": bottom_label,
    }
    blob = json.dumps(geom, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


DISCOUNT_KINDS = ("amount", "percent", "shipping")


class DiscountError(ValueError):
    """A discount code that does not apply; the message is ready to show to the customer."""


def normalize_discount_code(raw: Any) -> str:
    return re.sub(r"\s+", "", str(raw or "")).upper()


def shop_today() -> date:
    """Calendar date in the shop's own time zone, so a code runs through the end of its last day."""
    try:
        return datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    except ZoneInfoNotFoundError:
        return datetime.now(timezone.utc).date()


def check_discount_usable(rule: dict[str, Any] | None, lang: str = "nl", today: date | None = None) -> None:
    """Raise DiscountError when a code is unknown, switched off, expired, or used up."""
    if rule is None or not rule["active"]:
        raise DiscountError(_t(lang, "Deze kortingscode is niet geldig.", "This discount code is not valid."))
    if rule["expires_on"] and (today or shop_today()).isoformat() > rule["expires_on"]:
        raise DiscountError(_t(lang, "Deze kortingscode is verlopen.", "This discount code has expired."))
    if rule["max_uses"] is not None:
        if rule["used_count"] >= rule["max_uses"]:
            raise DiscountError(_t(lang, "Deze kortingscode is al gebruikt.", "This discount code has already been used."))
        if rule["used_count"] + rule["held_count"] >= rule["max_uses"]:
            raise DiscountError(
                _t(
                    lang,
                    "Deze kortingscode hoort bij een betaling die nog openstaat. Rond die betaling af of probeer het over een uur opnieuw.",
                    "This discount code belongs to a payment that is still open. Finish that payment or try again in an hour.",
                )
            )


def apply_discount(
    rule: dict[str, Any], subtotal_cents: int, shipping_cents: int, lang: str = "nl"
) -> tuple[int, int]:
    """Return (discount_cents, shipping_cents) for a usable code.

    The minimum spend and the free-shipping threshold both look at the adapter subtotal before
    discount. An amount or percentage never exceeds that subtotal, so it never pays for shipping.
    Mirrored by applyDiscount() in web/page.template.html.
    """
    minimum = rule["min_subtotal_cents"]
    if subtotal_cents < minimum:
        raise DiscountError(
            _t(
                lang,
                f"Deze code werkt bij minimaal {format_eur(minimum, lang)} aan adapters. Verzendkosten tellen niet mee.",
                f"This code needs at least {format_eur(minimum, lang)} in adapters. Shipping costs do not count.",
            )
        )
    if rule["kind"] == "shipping":
        if shipping_cents == 0:
            raise DiscountError(
                _t(
                    lang,
                    "De verzending is al gratis, u heeft deze code nu niet nodig.",
                    "Shipping is already free, so you do not need this code now.",
                )
            )
        return 0, 0
    if rule["kind"] == "percent":
        return (subtotal_cents * rule["value"] + 50) // 100, shipping_cents
    return min(rule["value"], subtotal_cents), shipping_cents


def discount_summary(order: dict[str, Any], lang: str = "nl") -> tuple[str, str] | None:
    """Return (label, value) for an order's discount line, or None without a code."""
    code = order.get("discount_code")
    if not code:
        return None
    label = _t(lang, f"Kortingscode {code}", f"Discount code {code}")
    cents = int(order.get("discount_cents") or 0)
    return label, (f"-{format_eur(cents, lang)}" if cents else _t(lang, "Gratis verzending", "Free shipping"))


def validate_address(
    customer_name: str,
    customer_email: str,
    street: str,
    house_number: str,
    postal_code: str,
    city: str,
    lang: str = "nl",
    country: str = HOME_COUNTRY,
    state: str = "",
) -> list[str]:
    errors: list[str] = []
    rate = open_countries().get(country)
    if rate is None:
        errors.append(
            _t(
                lang,
                f"Wij verzenden nog niet naar dit land, wel naar {shipping_area(lang)}.",
                f"We do not ship to this country yet. We ship to {shipping_area(lang)}.",
            )
        )
    if not customer_name.strip():
        errors.append(_t(lang, "Vul uw naam in.", "Enter your name."))
    if not EMAIL_RE.match(customer_email.strip()):
        errors.append(_t(lang, "Vul een geldig e-mailadres in.", "Enter a valid email address."))
    if not street.strip():
        errors.append(_t(lang, "Vul uw straatnaam in.", "Enter your street name."))
    if not house_number.strip():
        errors.append(_t(lang, "Vul uw huisnummer in.", "Enter your house number."))
    if rate and not re.match(rate["postcode_pattern"], postal_code.strip(), re.IGNORECASE):
        name, example = country_name(country, lang, in_sentence=True), rate["postcode_example"]
        errors.append(
            _t(
                lang,
                f"Vul een geldige postcode in voor {name} (bijv. {example}).",
                f"Enter a valid postal code for {name} (e.g. {example}).",
            )
        )
    if not city.strip():
        errors.append(_t(lang, "Vul uw woonplaats in.", "Enter your city."))
    if rate and rate.get("needs_state") and state.strip().upper() not in US_STATES:
        errors.append(_t(lang, "Vul de staat in als twee letters (bijv. TX).", "Enter the state as two letters (e.g. TX)."))
    return errors


def format_eur(cents: int, lang: str = "nl") -> str:
    euros = f"{cents / 100:.2f}"
    return f"€{euros.replace('.', ',')}" if lang == "nl" else f"€{euros}"


def describe_ends_bilingual(config: Configuration, lang: str = "nl") -> tuple[str, str]:
    """Human-readable summary of Top End and Bottom End for emails and packing slips."""
    def fmt_mm(val: float) -> str:
        s = f"{val:.1f}"
        return s.replace(".", ",") if lang == "nl" else s

    def face_label(m: str) -> str:
        if m == "inner":
            return _t(lang, "binnendiameter (schuift eroverheen)", "inner diameter (slides over)")
        return _t(lang, "buitendiameter (schuift erin)", "outer diameter (slides in)")

    if config.top_style == "cleantec":
        top_desc = _t(lang, "Festool CLEANTEC D27 slangmof", "Festool CLEANTEC D27 hose socket")
    elif config.top_style == "dyson":
        top_desc = _t(lang, "Dyson V6 / DC35–DC59 tip", "Dyson V6 / DC35–DC59 tip")
    else:
        top_desc = f"{fmt_mm(config.top_diameter)} mm {face_label(config.top_measurement)} ({config.top_length:.0f} mm)"

    bottom_desc = f"{fmt_mm(config.bottom_diameter)} mm {face_label(config.bottom_measurement)} ({config.bottom_length:.0f} mm)"
    return top_desc, bottom_desc


_TOP_PRESET_FILENAME_PREFIX: dict[str, str] = {
    "henry-numatic-32": "Numatic-Henry",
    "miele-35-plain": "Miele",
    "philips-32-or-35": "Philips",
    "karcher-wd-mv-dn35": "Karcher-WD",
    "bosch-karcher-dn35-plain": "Bosch-Karcher-DN35",
    "makita-sander-cuff": "Makita-Cuff",
}


def _slug_token(raw: str) -> str:
    """Transliterate and sanitize a filename segment into clean ASCII tokens."""
    norm = unicodedata.normalize("NFKD", (raw or "").strip())
    ascii_str = norm.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9.]+", "-", ascii_str)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-.")
    return cleaned


def _fmt_dim_token(val: float | None) -> str:
    if val is None:
        return ""
    rounded = round(float(val), 1)
    if abs(rounded - round(rounded)) < 1e-6:
        return f"{int(round(rounded))}mm"
    return f"{rounded:.1f}mm"


def build_stl_filename(
    config: Configuration,
    *,
    bottom_brand: str = "",
    bottom_model: str = "",
) -> str:
    """Build a descriptive, filesystem-safe STL filename for organizing an adapter library."""
    # Top side segment
    if config.top_style == "cleantec":
        top_part = "Festool-Cleantec-D27"
    elif config.top_style == "dyson":
        top_part = "Dyson-V6"
    else:
        top_fit = "over" if config.top_measurement == "inner" else "in"
        top_dim = f"{_fmt_dim_token(config.top_diameter)}-{top_fit}"
        prefix = _TOP_PRESET_FILENAME_PREFIX.get(config.preset_id or "", "")
        top_part = f"{prefix}-{top_dim}" if prefix else top_dim

    # Bottom side segment
    bot_fit = "over" if config.bottom_measurement == "inner" else "in"
    bot_dim = f"{_fmt_dim_token(config.bottom_diameter)}-{bot_fit}"
    b_brand = _slug_token(bottom_brand)
    b_model = _slug_token(bottom_model)
    if b_brand and b_model:
        # Avoid repeating brand if model_number already begins with it
        if b_model.lower().startswith(b_brand.lower()):
            bot_part = f"{b_model}-{bot_dim}"
        else:
            bot_part = f"{b_brand}-{b_model}-{bot_dim}"
    elif b_model:
        bot_part = f"{b_model}-{bot_dim}"
    elif b_brand:
        bot_part = f"{b_brand}-{bot_dim}"
    else:
        bot_part = bot_dim

    extras: list[str] = []
    if config.angle and abs(config.angle) > 1e-6:
        ang = int(round(config.angle)) if abs(config.angle - round(config.angle)) < 1e-6 else round(config.angle, 1)
        ang_str = f"neg{abs(ang)}" if ang < 0 else str(ang)
        extras.append(f"{ang_str}deg")
    if config.alignment == "edge":
        extras.append("edge")
    if config.stopper_side and config.stopper_side != "none":
        extras.append(f"stop-{_slug_token(config.stopper_side)}")

    stem = f"{top_part}_to_{bot_part}"
    if extras:
        stem = f"{stem}_{'_'.join(extras)}"
    # Enforce safe length and strictly ASCII filename characters
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem)[:120].strip("-._")
    return f"{safe_stem or 'adapter'}.stl"
