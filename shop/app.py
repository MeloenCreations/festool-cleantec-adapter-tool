"""FastAPI application for the Vacuum Adapter Shop (Slices 3, 4, and 5)."""

from __future__ import annotations

import base64
import csv
import io
import ipaddress
import json
import logging
import re
import shutil
import sqlite3
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import httpx
from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

import generate
from shop import adapters_views, admin_views, blog_data, blog_views, domain, guide_views, legal_views
from shop.config import ROOT, Settings
from shop.db import OrderStore
from shop.mailer import Mailer
from shop.mollie import MollieClient, MollieError
from shop.worker import PublicStlService, RateLimitExceeded, RenderWorker, StlRenderer

security = HTTPBasic(auto_error=False)
logger = logging.getLogger("vacuum_shop")


def _is_non_public_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
        return addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved
    except ValueError:
        return True


def extract_client_ip(request: Request) -> str:
    """Extract the real visitor IP behind Caddy / reverse proxies.

    Uses the rightmost non-private IP in X-Forwarded-For so a client cannot bypass
    IP lockouts by prepending a forged X-Forwarded-For value.
    """
    cf_ip = (request.headers.get("cf-connecting-ip") or "").strip()
    if cf_ip:
        return cf_ip[:64]
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        for part in reversed(parts):
            if not _is_non_public_ip(part):
                return part[:64]
        if parts:
            return parts[-1][:64]
    xri = (request.headers.get("x-real-ip") or "").strip()
    if xri:
        return xri[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return "unknown"


def _retry_after_seconds(blocked_until_iso: str) -> int:
    try:
        dt = datetime.fromisoformat(blocked_until_iso.replace("Z", "+00:00"))
        secs = int((dt - datetime.now(timezone.utc)).total_seconds())
        return max(60, secs)
    except ValueError:
        return 18000


def classify_device(user_agent: str) -> str:
    ua = (user_agent or "").lower()
    if not ua:
        return "desktop"
    if any(tok in ua for tok in ("bot", "crawler", "spider", "slurp", "headless", "curl/", "wget/", "python-httpx")):
        return "bot"
    if any(tok in ua for tok in ("iphone", "ipad", "ipod", "android", "mobile", "webos", "blackberry")):
        return "mobile"
    return "desktop"


class ContactSubmitRequest(BaseModel):
    topic: str = "other"
    name: str = ""
    email: str = ""
    country: str = ""
    model_or_order: str = ""
    message: str = ""
    language: str = "nl"
    form_token: str = ""
    website: str = ""


_SPAM_KEYWORDS_RE = re.compile(
    r"(?:<a\s+href=|\[url=|\bviagra\b|\bcialis\b|\bcasino\b|\bcrypto\s+signal|"
    r"\bbuy\s+backlinks\b|\bseo\s+agency\b|\bguest\s+post\b|\btelegram\s*@|"
    r"\bwhatsapp\s+me\b|\bporn\b|\bescort\b)",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_ALLOWED_TOPICS = {
    "model_request",
    "shipping_country",
    "payment_question",
    "measuring_help",
    "existing_order",
    "other",
}


class OrderItemInput(BaseModel):
    configuration: dict[str, Any]
    quantity: int = 1


class OrderCreateRequest(BaseModel):
    configuration: dict[str, Any] | None = None
    quantity: int = 1
    items: list[OrderItemInput] | None = None
    customer_name: str
    customer_email: str
    street: str
    house_number: str
    postal_code: str
    city: str
    country: str = domain.HOME_COUNTRY
    state: str = ""
    discount_code: str | None = None
    visitor_id: str | None = None
    session_id: str | None = None
    referrer: str | None = None


class DiscountCheckRequest(BaseModel):
    code: str = ""
    lang: str = "nl"


def _mollie_checkout_options(country: str, lang: str) -> dict[str, Any]:
    """iDEAL only works with Dutch banks; buyers abroad pick a method on Mollie's own page."""
    locales = {"BE": ("nl_BE", "en_BE"), "GB": ("nl_NL", "en_GB"), "US": ("nl_NL", "en_US")}
    nl_locale, en_locale = locales.get(country, ("nl_NL", "en_NL"))
    return {"method": "ideal" if country == "NL" else None, "locale": en_locale if lang == "en" else nl_locale}


def _euros_to_cents(raw: str) -> int:
    """Parse "5", "5,00" or "5.00" from an admin form field; empty means 0."""
    text = raw.replace("€", "").strip().replace(",", ".")
    if not text:
        return 0
    if not re.fullmatch(r"\d{1,6}(\.\d{1,2})?", text):
        raise ValueError(f"'{raw}' is not a valid amount in euros.")
    euros, _, decimals = text.partition(".")
    return int(euros) * 100 + int(decimals.ljust(2, "0") or 0)


def _discount_form_fields(
    kind: str, value: str, min_order: str, max_uses: str, expires_on: str
) -> dict[str, Any]:
    if kind == "percent":
        digits = value.replace("%", "").strip()
        if not digits.isdecimal():
            raise ValueError("A percentage must be a whole number.")
        number = int(digits)
    else:
        number = _euros_to_cents(value) if kind == "amount" else 0
    uses = max_uses.strip()
    if uses and not uses.isdecimal():
        raise ValueError("The maximum number of uses must be a whole number.")
    return {
        "kind": kind,
        "value": number,
        "min_subtotal_cents": _euros_to_cents(min_order),
        "max_uses": int(uses) if uses else None,
        "expires_on": expires_on.strip() or None,
    }


def create_app(
    settings: Settings | None = None,
    *,
    mollie_client: MollieClient | None = None,
    mailer: Mailer | None = None,
    stl_renderer: StlRenderer | None = None,
    pdok_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    cfg = settings or Settings.from_env()
    store = OrderStore(cfg.db_path)
    mollie = mollie_client or MollieClient(cfg.mollie_api_key)
    mail = mailer or Mailer(cfg)
    worker = RenderWorker(store, cfg, stl_renderer=stl_renderer)
    public_stl = PublicStlService(cfg, stl_renderer=stl_renderer)
    nl_address_cache: dict[tuple[str, str], dict[str, Any]] = {}
    telemetry_hits: dict[str, deque[float]] = defaultdict(deque)
    discount_misses: dict[str, deque[float]] = defaultdict(deque)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if cfg.start_background_worker:
            worker.start()
        else:
            worker.recover_on_startup()
        try:
            yield
        finally:
            if cfg.start_background_worker:
                await worker.stop()

    app = FastAPI(title="Vacuum Adapter Shop", lifespan=lifespan)
    app.state.settings = cfg
    app.state.store = store
    app.state.mollie = mollie
    app.state.mailer = mail
    app.state.worker = worker
    app.state.public_stl = public_stl

    @app.middleware("http")
    async def seo_and_cache_headers(request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        rel = path[len(cfg.base_path):] if cfg.base_path and path.startswith(cfg.base_path) else path
        if rel.startswith("/admin") or rel.startswith("/orders/") or rel.startswith("/api/"):
            response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
        elif rel.startswith("/static/") or rel in ("/favicon.ico", "/apple-touch-icon.png"):
            if response.status_code == 200:
                response.headers.setdefault("Cache-Control", "public, max-age=86400")
        return response

    router = APIRouter(prefix=cfg.base_path)

    def _raise_ip_locked(block: dict[str, Any]) -> None:
        retry_secs = _retry_after_seconds(block["blocked_until"])
        hrs, rem = divmod(retry_secs, 3600)
        mins = max(1, (rem + 59) // 60) if hrs == 0 else rem // 60
        wait_str = f"{hrs}h {mins}m" if hrs else f"{mins}m"
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. This IP is blocked for {wait_str}.",
            headers={"Retry-After": str(retry_secs)},
        )

    def require_admin(
        request: Request,
        credentials: HTTPBasicCredentials | None = Depends(security),
    ) -> str:
        client_ip = extract_client_ip(request)
        ua = request.headers.get("user-agent") or ""
        dev = classify_device(ua)
        active_block = store.get_active_ip_block(client_ip)
        if active_block is not None:
            store.record_admin_login_attempt(
                ip_address=client_ip,
                username=credentials.username if credentials else None,
                outcome="blocked",
                path=request.url.path,
                user_agent=ua,
                device_type=dev,
            )
            _raise_ip_locked(active_block)

        if credentials is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required.",
                headers={"WWW-Authenticate": "Basic"},
            )

        if not cfg.verify_admin_credentials(credentials.username, credentials.password):
            triggered_block = store.record_admin_login_attempt(
                ip_address=client_ip,
                username=credentials.username,
                outcome="failed",
                path=request.url.path,
                user_agent=ua,
                device_type=dev,
                max_allowed_failures=3,
                lockout_hours=5,
            )
            if triggered_block is not None:
                logger.warning(
                    "Admin IP lockout triggered for %s after %d failed attempts (until %s)",
                    client_ip,
                    triggered_block["failed_count"],
                    triggered_block["blocked_until"],
                )
                _raise_ip_locked(triggered_block)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid workshop admin credentials.",
                headers={"WWW-Authenticate": "Basic"},
            )

        store.record_admin_login_attempt(
            ip_address=client_ip,
            username=credentials.username,
            outcome="success",
            path=request.url.path,
            user_agent=ua,
            device_type=dev,
        )
        return credentials.username

    def require_worker(request: Request) -> str:
        auth = (request.headers.get("Authorization") or "").strip()
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
            if cfg.verify_worker_token(token):
                return "worker-token"
        if auth.lower().startswith("basic "):
            client_ip = extract_client_ip(request)
            ua = request.headers.get("user-agent") or ""
            dev = classify_device(ua)
            active_block = store.get_active_ip_block(client_ip)
            if active_block is not None:
                store.record_admin_login_attempt(
                    ip_address=client_ip,
                    username=None,
                    outcome="blocked",
                    path=request.url.path,
                    user_agent=ua,
                    device_type=dev,
                )
                _raise_ip_locked(active_block)
            try:
                decoded = base64.b64decode(auth[6:].strip()).decode("utf-8")
                user, pw = decoded.split(":", 1)
                if cfg.verify_admin_credentials(user, pw):
                    store.record_admin_login_attempt(
                        ip_address=client_ip,
                        username=user,
                        outcome="success",
                        path=request.url.path,
                        user_agent=ua,
                        device_type=dev,
                    )
                    return user
                triggered = store.record_admin_login_attempt(
                    ip_address=client_ip,
                    username=user,
                    outcome="failed",
                    path=request.url.path,
                    user_agent=ua,
                    device_type=dev,
                    max_allowed_failures=3,
                    lockout_hours=5,
                )
                if triggered is not None:
                    _raise_ip_locked(triggered)
            except HTTPException:
                raise
            except Exception:  # noqa: BLE001
                pass
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid worker or admin credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    def find_discount(raw_code: str, client_ip: str, lang: str) -> dict[str, Any]:
        """Return a usable discount code, or raise. Wrong codes are limited per IP against guessing."""
        misses = discount_misses[client_ip]
        now_m = time.monotonic()
        while misses and now_m - misses[0] > 900.0:
            misses.popleft()
        if len(misses) >= 15:
            raise HTTPException(
                status_code=429,
                detail=(
                    "Too many incorrect codes. Please try again in 15 minutes."
                    if lang == "en"
                    else "Te veel onjuiste codes. Probeer het over 15 minuten opnieuw."
                ),
            )
        rule = store.get_discount_code(raw_code)
        if rule is None:
            misses.append(now_m)
        elif not misses:
            discount_misses.pop(client_ip, None)
        domain.check_discount_usable(rule, lang)
        return rule  # type: ignore[return-value]

    async def after_order_paid(order: dict[str, Any]) -> None:
        """Start the render, log the sale, and send both emails. Run once per paid order."""
        worker.notify()
        try:
            # Record order_paid event(s) linked to the same order & original client IP if known
            orig_ip = "unknown"
            existing_evs = store.query_activity(days=0, search_query=order["order_id"], group_by="none", limit=10)["events"]
            for ev in existing_evs:
                if ev.get("order_id") == order["order_id"] and ev.get("ip_address"):
                    orig_ip = ev["ip_address"]
                    break
            for it in domain.order_items(order):
                store.record_event(
                    event_type="order_paid",
                    config_dict=it["config"],
                    config_url=it.get("config_url") or order["config_url"],
                    ip_address=orig_ip,
                    language=order["language"],
                    actor_name=order["customer_name"],
                    actor_email=order["customer_email"],
                    order_id=order["order_id"],
                    preset_id=it.get("preset_id"),
                    customized=bool(it.get("customized", False)),
                    quantity=int(it.get("quantity", 1)),
                )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to record order_paid activity for %s", order["order_id"])
        try:
            provider = await mail.send_order_confirmation(order)
            logger.info("Sent confirmation email for %s via %s", order["order_id"], provider)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to send confirmation email for %s", order["order_id"])
        try:
            await mail.send_workshop_new_order_alert(order)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to send workshop alert email for %s", order["order_id"])

    async def sync_payment_state(payment_id: str) -> dict[str, Any] | None:
        payment = await mollie.get_payment(payment_id)
        if not payment.get("found", True):
            return None
        p_status = payment.get("status")
        if p_status == "paid":
            transitioned, order = store.mark_paid_idempotent(
                payment_id, paid_at=payment.get("paidAt")
            )
            if transitioned and order is not None:
                await after_order_paid(order)
            return order
        if p_status in ("canceled", "expired", "failed"):
            store.mark_terminal_unpaid(payment_id, p_status)
        return store.get_order_by_payment_id(payment_id)

    @router.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def index_page(lang: str = "en") -> HTMLResponse:
        active_models = store.list_tool_models(active_only=True)
        cat_sum = adapters_views.catalog_summary(active_models)
        return HTMLResponse(
            generate.build_page(
                seller=cfg.seller_dict(),
                lang=lang,
                public_base_url=cfg.public_base_url,
                path_prefix=cfg.external_path_prefix,
                catalog_summary=cat_sum,
            )
        )

    if cfg.base_path:
        router.add_api_route("", index_page, methods=["GET", "HEAD"], response_class=HTMLResponse)

    @router.api_route("/contact", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def contact_page(lang: str = "en") -> HTMLResponse:
        return HTMLResponse(legal_views.render_contact_page(cfg, lang))

    @router.api_route("/voorwaarden", methods=["GET", "HEAD"], response_class=HTMLResponse)
    @router.api_route("/terms", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def terms_page(lang: str = "en") -> HTMLResponse:
        return HTMLResponse(legal_views.render_terms_page(cfg, lang))

    @router.api_route("/retour-en-pasgarantie", methods=["GET", "HEAD"], response_class=HTMLResponse)
    @router.api_route("/returns", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def returns_page(lang: str = "en") -> HTMLResponse:
        return HTMLResponse(legal_views.render_returns_page(cfg, lang))

    @router.api_route("/privacy", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def privacy_page(lang: str = "en") -> HTMLResponse:
        return HTMLResponse(legal_views.render_privacy_page(cfg, lang))

    @router.api_route("/adapters", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def adapters_directory_page(lang: str = "en") -> HTMLResponse:
        models = store.list_tool_models(active_only=True)
        return HTMLResponse(adapters_views.render_adapters_directory(models, cfg, lang, store.list_paid_orders(200)))

    @router.api_route("/meetgids", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def measuring_guide_page(lang: str = "en") -> HTMLResponse:
        return HTMLResponse(guide_views.render_measuring_guide_page(cfg, lang))

    @router.api_route("/blog", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def blog_index_page(lang: str = "en", cat: str = "") -> HTMLResponse:
        return HTMLResponse(blog_views.render_blog_index(cfg, lang, category=cat))

    @router.api_route("/blog/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def blog_article_page(slug: str, lang: str = "en") -> HTMLResponse:
        post = blog_data.get_post(slug)
        if post is None:
            raise HTTPException(status_code=404, detail="Article not found.")
        return HTMLResponse(blog_views.render_blog_post(post, cfg, lang))

    @router.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
    async def robots_txt() -> Response:
        return Response(content=blog_views.render_robots_txt(cfg), media_type="text/plain; charset=utf-8")

    @router.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
    async def sitemap_xml() -> Response:
        return Response(content=blog_views.render_sitemap_xml(cfg), media_type="application/xml; charset=utf-8")

    @router.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
    async def favicon_ico() -> FileResponse:
        target = (ROOT / "static" / "favicon.ico").resolve()
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Favicon not found.")
        return FileResponse(target, media_type="image/x-icon")

    @router.api_route("/apple-touch-icon.png", methods=["GET", "HEAD"], include_in_schema=False)
    async def apple_touch_icon() -> FileResponse:
        target = (ROOT / "static" / "apple-touch-icon.png").resolve()
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Icon not found.")
        return FileResponse(target, media_type="image/png")

    @router.api_route("/static/{file_path:path}", methods=["GET", "HEAD"])
    async def static_asset(file_path: str) -> FileResponse:
        static_root = (ROOT / "static").resolve()
        target = (static_root / file_path).resolve()
        if not str(target).startswith(str(static_root)) or not target.is_file():
            raise HTTPException(status_code=404, detail="Asset not found.")
        # Mail apps load the shop's fonts from another origin
        headers = {"Access-Control-Allow-Origin": "*"} if target.suffix == ".woff2" else None
        return FileResponse(target, headers=headers)

    @router.get("/health")
    async def health() -> JSONResponse:
        db_ok = store.ping()
        openscad_path = shutil.which(cfg.openscad_binary)
        return JSONResponse(
            {
                "status": "ok" if db_ok else "degraded",
                "db": db_ok,
                "openscad_found": bool(openscad_path),
                "base_path": cfg.base_path or "/",
            }
        )

    @router.get("/api/presets")
    async def api_presets() -> JSONResponse:
        return JSONResponse(domain.load_presets_data())

    @router.get("/api/models")
    async def api_models() -> JSONResponse:
        models = store.list_tool_models(active_only=True)
        brands = store.list_tool_brands(active_only=True)
        return JSONResponse(
            {"models": models, "brands": brands},
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/api/nl-address")
    async def api_nl_address(postcode: str = "", house_number: str = "") -> JSONResponse:
        compact_pc = re.sub(r"\s+", "", postcode or "").upper()
        if not re.fullmatch(r"[1-9][0-9]{3}[A-Z]{2}", compact_pc):
            return JSONResponse({"found": False, "error": "invalid_postcode"})
        num_match = re.match(r"^\s*(\d+)\s*([a-zA-Z0-9-]*)", house_number or "")
        if not num_match:
            return JSONResponse({"found": False, "error": "invalid_house_number"})

        huisnummer = num_match.group(1)
        addition = num_match.group(2).strip().upper()
        cache_key = (compact_pc, f"{huisnummer}{addition}")
        if cache_key in nl_address_cache:
            return JSONResponse(nl_address_cache[cache_key])

        formatted_pc = f"{compact_pc[:4]} {compact_pc[4:]}"
        try:
            async with httpx.AsyncClient(timeout=3.5, transport=pdok_transport) as client:
                resp = await client.get(
                    "https://api.pdok.nl/bzk/locatieserver/search/v3_1/free",
                    params=[
                        ("q", f"{compact_pc} {huisnummer} {addition}".strip()),
                        ("fq", "type:adres"),
                        ("fq", f"postcode:{compact_pc}"),
                        ("fq", f"huisnummer:{huisnummer}"),
                        ("rows", "5"),
                        ("fl", "straatnaam,woonplaatsnaam,postcode,huisnummer,huisletter,huisnummertoevoeging"),
                    ],
                )
            if resp.status_code != 200:
                return JSONResponse({"found": False, "unavailable": True})
            docs = resp.json().get("response", {}).get("docs", [])
        except Exception:  # noqa: BLE001
            return JSONResponse({"found": False, "unavailable": True})

        if not docs:
            result = {"found": False}
            if len(nl_address_cache) < 1000:
                nl_address_cache[cache_key] = result
            return JSONResponse(result)

        picked = docs[0]
        if addition:
            for d in docs:
                d_add = (str(d.get("huisletter") or "") + str(d.get("huisnummertoevoeging") or "")).strip().upper()
                if d_add == addition:
                    picked = d
                    break

        street = str(picked.get("straatnaam") or "").strip()
        city = str(picked.get("woonplaatsnaam") or "").strip()
        if not street or not city:
            return JSONResponse({"found": False})

        result = {
            "found": True,
            "postcode": formatted_pc,
            "house_number": house_number.strip(),
            "street": street,
            "city": city,
        }
        if len(nl_address_cache) < 1000:
            nl_address_cache[cache_key] = result
        return JSONResponse(result)

    @router.post("/api/evaluate")
    async def api_evaluate(payload: dict[str, Any]) -> JSONResponse:
        if isinstance(payload.get("items"), list):
            lang = "en" if str(payload.get("lang", "nl")).lower() == "en" else "nl"
            raw_items = [
                (
                    domain.config_from_dict(it.get("configuration", it)),
                    int(it.get("quantity", 1)),
                )
                for it in payload["items"]
            ]
            if raw_items:
                lang = raw_items[0][0].lang
            cart_res = domain.evaluate_cart(raw_items, lang=lang)
            return JSONResponse(cart_res.to_dict())
        quantity = int(payload.get("quantity", 1))
        config = domain.config_from_dict(payload.get("configuration", payload))
        result = domain.evaluate(config, quantity=quantity)
        return JSONResponse(result.to_dict())

    @router.post("/api/contact")
    async def api_contact_submit(body: ContactSubmitRequest, request: Request) -> JSONResponse:
        lang = "en" if str(body.language).lower() == "en" else "nl"
        client_ip = extract_client_ip(request)
        ok_msg = (
            "Thank you! Your message has been sent. We will reply by email."
            if lang == "en"
            else "Bedankt! Uw bericht is verstuurd. Wij antwoorden per e-mail."
        )

        # 1) Persistent IP rate limits (3/hour, 6/day)
        if (
            store.count_recent_contact_submissions(client_ip, hours=1) >= 3
            or store.count_recent_contact_submissions(client_ip, hours=24) >= 6
        ):
            raise HTTPException(
                status_code=429,
                detail=(
                    "Too many messages from your connection. Please try again later or email us directly."
                    if lang == "en"
                    else "U heeft te veel berichten in korte tijd verstuurd. Probeer het later opnieuw of mail ons direct."
                ),
            )

        topic = body.topic if body.topic in _ALLOWED_TOPICS else "other"

        # 2) Hidden honeypot trap -> shadow-drop silently without emailing
        if (body.website or "").strip():
            store.create_contact_message(
                ip_address=client_ip,
                language=lang,
                topic=topic,
                name=body.name or "(bot)",
                email=body.email or "spam@invalid",
                country=body.country,
                model_or_order=body.model_or_order,
                message=body.message or "(honeypot)",
                is_spam=True,
                spam_reason="honeypot",
            )
            return JSONResponse({"ok": True, "message": ok_msg})

        # 3) Signed HMAC timestamp token (blocks instant bots & forged cross-site posts)
        token_ok, token_reason = cfg.verify_contact_token(body.form_token)
        if not token_ok:
            if token_reason in ("too_fast", "invalid_token"):
                store.create_contact_message(
                    ip_address=client_ip,
                    language=lang,
                    topic=topic,
                    name=body.name or "(bot)",
                    email=body.email or "spam@invalid",
                    country=body.country,
                    model_or_order=body.model_or_order,
                    message=body.message or f"({token_reason})",
                    is_spam=True,
                    spam_reason=token_reason,
                )
            if token_reason == "too_fast":
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Please take a moment before submitting the form."
                        if lang == "en"
                        else "Even geduld — verstuur het formulier niet direct na het openen van de pagina."
                    ),
                )
            raise HTTPException(
                status_code=400,
                detail=(
                    "This form session expired. Please refresh the page and try again."
                    if lang == "en"
                    else "De formuliersessie is verlopen. Vernieuw de pagina en probeer het opnieuw."
                ),
            )

        # 4) Input validation
        errors: list[str] = []
        if len(body.name.strip()) < 2:
            errors.append("Please enter your name." if lang == "en" else "Vul uw naam in.")
        if not domain.EMAIL_RE.match(body.email.strip()):
            errors.append("Please enter a valid email address." if lang == "en" else "Vul een geldig e-mailadres in.")
        if len(body.message.strip()) < 10:
            errors.append(
                "Please enter a message of at least 10 characters."
                if lang == "en"
                else "Vul een bericht in van minimaal 10 tekens."
            )
        if len(body.message.strip()) > 3000:
            errors.append(
                "Message is too long (max 3000 characters)."
                if lang == "en"
                else "Uw bericht is te lang (maximaal 3000 tekens)."
            )
        if errors:
            raise HTTPException(status_code=422, detail=errors)

        # 5) Content & link spam filter -> shadow-drop silently without emailing
        combined_text = f"{body.name} {body.model_or_order} {body.message}"
        url_count = len(_URL_RE.findall(combined_text))
        if url_count > 2 or _SPAM_KEYWORDS_RE.search(combined_text):
            store.create_contact_message(
                ip_address=client_ip,
                language=lang,
                topic=topic,
                name=body.name,
                email=body.email,
                country=body.country,
                model_or_order=body.model_or_order,
                message=body.message,
                is_spam=True,
                spam_reason="spam_content",
            )
            return JSONResponse({"ok": True, "message": ok_msg})

        # 6) Duplicate message guard (24h)
        if store.has_duplicate_contact_message(client_ip, body.email, body.message):
            store.create_contact_message(
                ip_address=client_ip,
                language=lang,
                topic=topic,
                name=body.name,
                email=body.email,
                country=body.country,
                model_or_order=body.model_or_order,
                message=body.message,
                is_spam=True,
                spam_reason="duplicate",
            )
            raise HTTPException(
                status_code=429,
                detail=(
                    "You already sent this message recently."
                    if lang == "en"
                    else "U heeft dit bericht recent al verstuurd."
                ),
            )

        saved = store.create_contact_message(
            ip_address=client_ip,
            language=lang,
            topic=topic,
            name=body.name,
            email=body.email,
            country=body.country,
            model_or_order=body.model_or_order,
            message=body.message,
            is_spam=False,
        )
        try:
            await mail.send_contact_inquiry(saved)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to email contact inquiry #%s to support", saved["id"])
        try:
            await mail.send_contact_confirmation(saved)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to email contact confirmation #%s to customer", saved["id"])
        return JSONResponse({"ok": True, "id": saved["id"], "message": ok_msg})

    @router.post("/api/telemetry")
    async def api_telemetry(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except Exception:  # noqa: BLE001
            return JSONResponse({"ok": False})
        if not isinstance(payload, dict):
            return JSONResponse({"ok": False})
        event_type = str(payload.get("event_type") or "").strip()
        if event_type not in ("creator_try", "cart_add"):
            return JSONResponse({"ok": False})

        client_ip = extract_client_ip(request)
        now_m = time.monotonic()
        dq = telemetry_hits[client_ip]
        while dq and now_m - dq[0] > 3600.0:
            dq.popleft()
        if len(dq) >= 180:
            return JSONResponse({"ok": True, "throttled": True})
        dq.append(now_m)

        raw_cfg = payload.get("configuration")
        if not isinstance(raw_cfg, dict):
            return JSONResponse({"ok": False})
        config = domain.config_from_dict(raw_cfg)
        qty = max(1, min(20, int(payload.get("quantity") or 1)))
        ev = domain.evaluate(config, quantity=qty)
        ua = request.headers.get("user-agent") or ""
        ref = str(payload.get("referrer") or request.headers.get("referer") or "").strip()
        store.record_event(
            event_type=event_type,
            config_dict=config.to_dict(),
            config_url=ev.url_query,
            ip_address=client_ip,
            visitor_id=str(payload.get("visitor_id") or ""),
            session_id=str(payload.get("session_id") or ""),
            user_agent=ua,
            device_type=classify_device(ua),
            referrer=ref,
            language=config.lang,
            preset_id=ev.preset_id,
            customized=ev.customized,
            quantity=qty,
            dedupe_window_seconds=600 if event_type == "creator_try" else 0,
        )
        return JSONResponse({"ok": True})

    @router.post("/api/stl")
    async def api_free_stl(request: Request) -> Response:
        payload = await request.json()
        raw_cfg = payload.get("configuration", payload)
        if isinstance(raw_cfg, dict):
            raw_cfg = dict(raw_cfg)
            if not raw_cfg.get("bottom_brand") and payload.get("bottom_brand"):
                raw_cfg["bottom_brand"] = payload.get("bottom_brand")
            if not raw_cfg.get("bottom_model") and payload.get("bottom_model"):
                raw_cfg["bottom_model"] = payload.get("bottom_model")
        config = domain.config_from_dict(raw_cfg)
        client_ip = extract_client_ip(request)
        try:
            stl_bytes = await public_stl.render_or_cached(config, client_ip=client_ip)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RateLimitExceeded as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        try:
            ev = domain.evaluate(config, quantity=1)
            ua = request.headers.get("user-agent") or ""
            store.record_event(
                event_type="stl_download",
                config_dict=config.to_dict(),
                config_url=ev.url_query,
                ip_address=client_ip,
                visitor_id=str(payload.get("visitor_id") or request.headers.get("x-visitor-id") or ""),
                session_id=str(payload.get("session_id") or request.headers.get("x-session-id") or ""),
                user_agent=ua,
                device_type=classify_device(ua),
                referrer=str(payload.get("referrer") or request.headers.get("referer") or ""),
                language=config.lang,
                preset_id=ev.preset_id,
                customized=ev.customized,
                quantity=1,
            )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to log stl_download activity event")
        filename = domain.build_stl_filename(
            config,
            bottom_brand=config.bottom_brand or str(payload.get("bottom_brand") or ""),
            bottom_model=config.bottom_model or str(payload.get("bottom_model") or ""),
        )
        return Response(
            content=stl_bytes,
            media_type="model/stl",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            },
        )

    @router.post("/api/discount")
    async def api_discount(body: DiscountCheckRequest, request: Request) -> JSONResponse:
        """Look up a code. The cart applies it live; /api/orders checks everything again."""
        lang = "en" if body.lang.lower() == "en" else "nl"
        try:
            rule = find_discount(body.code, extract_client_ip(request), lang)
        except domain.DiscountError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return JSONResponse({k: rule[k] for k in ("code", "kind", "value", "min_subtotal_cents")})

    @router.post("/api/orders")
    async def api_create_order(body: OrderCreateRequest, request: Request) -> JSONResponse:
        raw_items: list[tuple[domain.Configuration, int]] = []
        if body.items is not None:
            for it in body.items:
                raw_items.append((domain.config_from_dict(it.configuration), int(it.quantity)))
        elif body.configuration is not None:
            raw_items.append((domain.config_from_dict(body.configuration), int(body.quantity)))

        lang = raw_items[0][0].lang if raw_items else "nl"
        country = body.country.strip().upper()
        # An unknown country is priced as NL only to report it with the other errors below.
        priced_country = country if country in domain.open_countries() else domain.HOME_COUNTRY
        cart_eval = domain.evaluate_cart(raw_items, lang=lang, country=priced_country)
        errors = list(cart_eval.errors)
        errors.extend(
            domain.validate_address(
                body.customer_name,
                body.customer_email,
                body.street,
                body.house_number,
                body.postal_code,
                body.city,
                lang=lang,
                country=country,
                state=body.state,
            )
        )
        if errors:
            raise HTTPException(status_code=422, detail=errors)

        discount_code: str | None = None
        discount_cents, shipping_cents = 0, cart_eval.shipping_cents
        if domain.normalize_discount_code(body.discount_code):
            # A code that does not apply stops the order, so nobody pays more than they saw.
            try:
                rule = find_discount(str(body.discount_code), extract_client_ip(request), lang)
                discount_cents, shipping_cents = domain.apply_discount(
                    rule, cart_eval.subtotal_cents, shipping_cents, lang
                )
            except domain.DiscountError as exc:
                raise HTTPException(status_code=422, detail=[str(exc)]) from exc
            discount_code = rule["code"]
        total_cents = cart_eval.subtotal_cents - discount_cents + shipping_cents
        is_free = total_cents == 0

        first_item = cart_eval.item_dicts[0]
        create_kwargs: dict[str, Any] = dict(
            config_dict=first_item["config"],
            config_url=first_item["config_url"],
            preset_id=first_item["preset_id"],
            customized=any(it["customized"] for it in cart_eval.item_dicts),
            quantity=cart_eval.total_quantity,
            unit_price_cents=first_item["unit_price_cents"],
            subtotal_cents=cart_eval.subtotal_cents,
            shipping_cents=shipping_cents,
            total_cents=total_cents,
            vat_cents=domain.extract_vat_cents(total_cents, country),
            language=lang,
            customer_name=body.customer_name.strip(),
            customer_email=body.customer_email.strip(),
            street=body.street.strip(),
            house_number=body.house_number.strip(),
            postal_code=body.postal_code.strip().upper(),
            city=body.city.strip(),
            country=country,
            state=body.state.strip().upper() if domain.SHIPPING_COUNTRIES[country].get("needs_state") else "",
            items=cart_eval.item_dicts,
            discount_code=discount_code,
            discount_cents=discount_cents,
            initial_status="paid" if is_free else "pending_payment",
            initial_render_status="queued" if is_free else "none",
        )
        try:
            order = store.create_order(**create_kwargs)
        except domain.DiscountError as exc:
            raise HTTPException(status_code=422, detail=[str(exc)]) from exc
        redirect_url = cfg.absolute_url(f"/orders/{order['order_id']}?token={order['public_token']}")
        desc_suffix = f" ({order['item_count']}x)" if order["item_count"] > 1 else ""
        # Mollie cannot take a €0 payment (ADR-0002), so a fully discounted order is paid right away.
        payment = {"id": None, "checkout_url": redirect_url}
        if not is_free:
            try:
                payment = await mollie.create_payment(
                    amount_cents=order["total_cents"],
                    description=f"{cfg.shop_company_name} Adapter {order['order_id']}{desc_suffix}",
                    redirect_url=redirect_url,
                    webhook_url=cfg.webhook_url(),
                    metadata={
                        "order_id": order["order_id"],
                        "order_type": "initial",
                        "item_count": order["item_count"],
                    },
                    **_mollie_checkout_options(country, lang),
                    idempotency_key=f"order-{order['order_id']}-{uuid.uuid4().hex[:8]}",
                )
            except MollieError as exc:
                if discount_code:
                    store.mark_payment_not_started(order["order_id"])
                raise HTTPException(status_code=502, detail=str(exc)) from exc

            store.set_mollie_payment_id(order["order_id"], payment["id"])

        try:
            client_ip = extract_client_ip(request)
            ua = request.headers.get("user-agent") or ""
            ref = str(body.referrer or request.headers.get("referer") or "")
            for it in domain.order_items(order):
                store.record_event(
                    event_type="order_created",
                    config_dict=it["config"],
                    config_url=it.get("config_url") or order["config_url"],
                    ip_address=client_ip,
                    visitor_id=body.visitor_id or "",
                    session_id=body.session_id or "",
                    user_agent=ua,
                    device_type=classify_device(ua),
                    referrer=ref,
                    language=lang,
                    actor_name=order["customer_name"],
                    actor_email=order["customer_email"],
                    order_id=order["order_id"],
                    preset_id=it.get("preset_id"),
                    customized=bool(it.get("customized", False)),
                    quantity=int(it.get("quantity", 1)),
                )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to log order_created activity for %s", order["order_id"])
        if is_free:
            await after_order_paid(order)
        return JSONResponse(
            {
                "order_id": order["order_id"],
                "public_token": order["public_token"],
                "mollie_payment_id": payment["id"],
                "checkout_url": payment["checkout_url"],
                "total_cents": order["total_cents"],
                "item_count": order["item_count"],
                "total_quantity": order["quantity"],
            }
        )

    @router.post("/api/webhooks/mollie")
    async def api_mollie_webhook(id: str = Form(default="")) -> Response:  # noqa: A002
        payment_id = id.strip()
        if not payment_id:
            return Response(status_code=200)
        existing = store.get_order_by_payment_id(payment_id)
        if existing is None:
            # Always return 200 OK for unknown IDs per Mollie best practices (ADR-0002).
            return Response(status_code=200)
        await sync_payment_state(payment_id)
        return Response(status_code=200)

    @router.get("/orders/{order_id}", response_class=HTMLResponse)
    async def order_return_page(order_id: str, token: str = "") -> HTMLResponse:
        order = store.get_order(order_id)
        if order is None or order["public_token"] != token:
            raise HTTPException(status_code=404, detail="Order not found.")
        if order["status"] == "pending_payment" and order.get("mollie_payment_id"):
            try:
                updated = await sync_payment_state(order["mollie_payment_id"])
                if updated is not None:
                    order = updated
            except MollieError:
                pass
        return HTMLResponse(admin_views.render_order_return_page(order, cfg))

    @router.get("/api/orders/{order_id}/status")
    async def api_order_status(order_id: str, token: str = "") -> JSONResponse:
        order = store.get_order(order_id)
        if order is None or order["public_token"] != token:
            raise HTTPException(status_code=404, detail="Order not found.")
        return JSONResponse(
            {
                "order_id": order["order_id"],
                "status": order["status"],
                "render_status": order["render_status"],
            }
        )

    # ------------------------------------------------------------------
    # Workshop Admin (/vacuum/admin)
    # ------------------------------------------------------------------
    @router.get("/admin", response_class=HTMLResponse)
    async def admin_dashboard(
        status: str = "all",
        q: str = "",
        flash: str = "",
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        orders = store.list_orders(status_filter=status, search_query=q)
        return HTMLResponse(
            admin_views.render_admin_dashboard(orders, status, cfg, flash=flash, search_query=q)
        )

    @router.get("/admin/models", response_class=HTMLResponse)
    async def admin_models(
        brand: str = "",
        q: str = "",
        flash: str = "",
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        models = store.list_tool_models(active_only=False, brand=brand, search_query=q)
        all_brands = store.list_tool_brands(active_only=False)
        return HTMLResponse(
            admin_views.render_models_dashboard(
                models, all_brands, {"brand": brand, "q": q}, cfg, flash=flash
            )
        )

    @router.post("/admin/models/create")
    async def admin_create_model(
        brand: str = Form(...),
        model_number: str = Form(...),
        diameter_mm: float = Form(...),
        measurement: str = Form(...),
        length_mm: int = Form(default=28),
        description_nl: str = Form(default=""),
        description_en: str = Form(default=""),
        notes: str = Form(default=""),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        try:
            created = store.create_tool_model(
                brand=brand,
                model_number=model_number,
                diameter_mm=diameter_mm,
                measurement=measurement,
                length_mm=length_mm,
                description_nl=description_nl,
                description_en=description_en,
                notes=notes,
                active=True,
            )
            msg = f"Added {created['brand']} {created['model_number']} ({created['diameter_mm']:.1f} mm)"
        except (ValueError, sqlite3.IntegrityError) as exc:
            msg = f"Could not add model: {exc}"
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin/models?flash={quote_plus(msg)}",
            status_code=303,
        )

    @router.post("/admin/models/{model_id}/update")
    async def admin_update_model(
        model_id: int,
        brand: str = Form(...),
        model_number: str = Form(...),
        diameter_mm: float = Form(...),
        measurement: str = Form(...),
        length_mm: int = Form(default=28),
        description_nl: str = Form(default=""),
        description_en: str = Form(default=""),
        notes: str = Form(default=""),
        active: str = Form(default=""),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        try:
            updated = store.update_tool_model(
                model_id,
                brand=brand,
                model_number=model_number,
                diameter_mm=diameter_mm,
                measurement=measurement,
                length_mm=length_mm,
                description_nl=description_nl,
                description_en=description_en,
                notes=notes,
                active=(active == "1"),
            )
            if updated is None:
                raise HTTPException(status_code=404, detail="Model not found.")
            msg = f"Saved {updated['brand']} {updated['model_number']} ({updated['diameter_mm']:.1f} mm)"
        except (ValueError, sqlite3.IntegrityError) as exc:
            msg = f"Could not save model #{model_id}: {exc}"
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin/models?flash={quote_plus(msg)}",
            status_code=303,
        )

    @router.post("/admin/models/{model_id}/delete")
    async def admin_delete_model(
        model_id: int,
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        store.delete_tool_model(model_id)
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin/models?flash={quote_plus(f'Deleted model #{model_id}')}",
            status_code=303,
        )

    def _discounts_redirect(msg: str) -> RedirectResponse:
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin/discounts?flash={quote_plus(msg)}", status_code=303
        )

    @router.get("/admin/discounts", response_class=HTMLResponse)
    async def admin_discounts(flash: str = "", _user: str = Depends(require_admin)) -> HTMLResponse:
        return HTMLResponse(admin_views.render_discounts_dashboard(store.list_discount_codes(), cfg, flash=flash))

    @router.post("/admin/discounts/create")
    async def admin_create_discount(
        code: str = Form(default=""),
        kind: str = Form(...),
        value: str = Form(default=""),
        min_order: str = Form(default=""),
        max_uses: str = Form(default=""),
        expires_on: str = Form(default=""),
        note: str = Form(default=""),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        try:
            fields = _discount_form_fields(kind, value, min_order, max_uses, expires_on)
            created = store.create_discount_code(code=code, note=note, **fields)
            return _discounts_redirect(f"Created {created['code']}. Customers can use it now.")
        except (ValueError, sqlite3.IntegrityError) as exc:
            return _discounts_redirect(f"Could not create the code: {exc}")

    @router.post("/admin/discounts/{code}/update")
    async def admin_update_discount(
        code: str,
        kind: str = Form(...),
        value: str = Form(default=""),
        min_order: str = Form(default=""),
        max_uses: str = Form(default=""),
        expires_on: str = Form(default=""),
        note: str = Form(default=""),
        active: str = Form(default=""),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        try:
            fields = _discount_form_fields(kind, value, min_order, max_uses, expires_on)
            updated = store.update_discount_code(code, note=note, active=(active == "1"), **fields)
        except ValueError as exc:
            return _discounts_redirect(f"Could not save {code}: {exc}")
        if updated is None:
            raise HTTPException(status_code=404, detail="Discount code not found.")
        return _discounts_redirect(f"Saved {code}.")

    @router.post("/admin/discounts/{code}/delete")
    async def admin_delete_discount(code: str, _user: str = Depends(require_admin)) -> RedirectResponse:
        if store.delete_discount_code(code):
            return _discounts_redirect(f"Deleted {code}.")
        return _discounts_redirect(f"{code} was used in an order, so it can only be switched off.")

    @router.get("/admin/messages", response_class=HTMLResponse)
    async def admin_messages(
        status: str = "active",
        flash: str = "",
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        safe_status = status if status in ("active", "new", "replied", "archived", "spam") else "active"
        data = store.list_contact_messages(status_filter=safe_status)
        return HTMLResponse(
            admin_views.render_messages_dashboard(data, safe_status, cfg, flash=flash)
        )

    @router.post("/admin/messages/{message_id}/status")
    async def admin_update_message_status(
        message_id: int,
        status: str = Form(...),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        if status not in ("new", "replied", "archived"):
            raise HTTPException(status_code=400, detail="Invalid message status.")
        store.update_contact_status(message_id, status)
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin/messages?flash=Updated+message+%23{message_id}+to+{status}",
            status_code=303,
        )

    @router.get("/admin/security", response_class=HTMLResponse)
    async def admin_security(
        days: int = 30,
        outcome: str = "all",
        q: str = "",
        flash: str = "",
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        filters = {
            "days": days if days in (0, 1, 7, 30, 90) else 30,
            "outcome": outcome if outcome in ("all", "failed", "blocked", "success") else "all",
            "q": q,
        }
        data = store.query_login_history(
            days=filters["days"],
            outcome=filters["outcome"],
            search_query=filters["q"],
            limit=200,
        )
        return HTMLResponse(
            admin_views.render_security_dashboard(data, filters, cfg, flash=flash)
        )

    @router.post("/admin/security/unblock")
    async def admin_unblock_ip(
        ip_address: str = Form(...),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        cleaned = ip_address.strip()
        store.unblock_ip(cleaned)
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin/security?flash=Unblocked+{cleaned}",
            status_code=303,
        )

    @router.get("/admin/activity", response_class=HTMLResponse)
    async def admin_activity(
        days: int = 30,
        event_type: str = "all",
        top_style: str = "all",
        custom_filter: str = "all",
        preset_id: str = "",
        feature: str = "all",
        device: str = "all",
        q: str = "",
        group_by: str = "spec",
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        filters = {
            "days": days if days in (0, 1, 7, 30, 90) else 30,
            "event_type": event_type,
            "top_style": top_style,
            "custom_filter": custom_filter,
            "preset_id": preset_id,
            "feature": feature,
            "device": device,
            "q": q,
            "group_by": group_by if group_by in ("spec", "diameter", "preset", "visitor", "day", "none") else "spec",
        }
        data = store.query_activity(
            days=filters["days"],
            event_type=filters["event_type"],
            top_style=filters["top_style"],
            custom_filter=filters["custom_filter"],
            preset_id=filters["preset_id"],
            feature=filters["feature"],
            device=filters["device"],
            search_query=filters["q"],
            group_by=filters["group_by"],
            limit=150,
        )
        return HTMLResponse(admin_views.render_activity_dashboard(data, filters, cfg))

    @router.get("/admin/activity.csv")
    async def admin_activity_csv(
        days: int = 30,
        event_type: str = "all",
        top_style: str = "all",
        custom_filter: str = "all",
        preset_id: str = "",
        feature: str = "all",
        device: str = "all",
        q: str = "",
        _user: str = Depends(require_admin),
    ) -> Response:
        data = store.query_activity(
            days=days if days in (0, 1, 7, 30, 90) else 30,
            event_type=event_type,
            top_style=top_style,
            custom_filter=custom_filter,
            preset_id=preset_id,
            feature=feature,
            device=device,
            search_query=q,
            group_by="none",
            limit=2000,
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "timestamp_utc", "event_type", "who_name", "who_email", "ip_address",
            "device", "language", "order_id", "preset_id", "customized",
            "spec_signature", "top_style", "top_diameter", "top_measurement",
            "bottom_diameter", "bottom_measurement", "angle", "alignment",
            "stopper_side", "wall_thickness", "quantity", "referrer",
        ])
        for ev in data["events"]:
            writer.writerow([
                ev["created_at"], ev["event_type"], ev.get("known_name") or "",
                ev.get("known_email") or "", ev["ip_address"], ev["device_type"],
                ev["language"], ev.get("order_id") or "", ev.get("preset_id") or "custom",
                "yes" if ev["customized"] else "no", ev["spec_signature"],
                ev["top_style"], ev.get("top_diameter") or "", ev.get("top_measurement") or "",
                ev.get("bottom_diameter") or "", ev.get("bottom_measurement") or "",
                ev["angle"], ev["alignment"], ev["stopper_side"], ev["wall_thickness"],
                ev["quantity"], ev.get("referrer") or "",
            ])
        return Response(
            content=buf.getvalue().encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="vacuumadapter-activity.csv"'},
        )

    @router.post("/admin/orders/{order_id}/status")
    async def admin_update_status(
        order_id: str,
        status: str = Form(...),
        tracking_code: str = Form(default=""),
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        existing = store.get_order(order_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        prev_status = existing["status"]
        updated = store.update_status(order_id, status, tracking_code=tracking_code)
        if updated and status == "posted" and prev_status != "posted":
            await mail.send_order_posted(updated)
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin?flash=Updated+{order_id}+to+{status}",
            status_code=303,
        )

    @router.post("/admin/orders/{order_id}/retry-render")
    async def admin_retry_render(
        order_id: str,
        _user: str = Depends(require_admin),
    ) -> RedirectResponse:
        if store.get_order(order_id) is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        store.requeue_render(order_id)
        worker.notify()
        return RedirectResponse(
            url=f"{cfg.external_path_prefix}/admin?flash=Requeued+render+for+{order_id}",
            status_code=303,
        )

    @router.post("/admin/orders/{order_id}/reprint")
    async def admin_create_reprint(
        order_id: str,
        reprint_type: str = Form(...),
        new_bottom_diameter: str = Form(default=""),
        item_index: int = Form(default=1),
        _user: str = Depends(require_admin),
    ) -> JSONResponse:
        parent = store.get_order(order_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent order not found.")
        parent_items = domain.order_items(parent)
        picked = next(
            (it for it in parent_items if int(it.get("item_index", 1)) == int(item_index)),
            parent_items[0],
        )
        cfg_dict = dict(picked["config"])
        if new_bottom_diameter.strip():
            cfg_dict["bottom_diameter"] = float(new_bottom_diameter.strip())
        new_cfg = domain.config_from_dict(cfg_dict)
        ev = domain.evaluate(new_cfg, quantity=1)
        if not ev.valid:
            raise HTTPException(status_code=422, detail=ev.errors)

        sub, ship, tot, vat = domain.calculate_reprint_pricing(reprint_type, parent["country"])
        is_free = reprint_type == "reprint_fit_error"
        child = store.create_order(
            config_dict=new_cfg.to_dict(),
            config_url=ev.url_query,
            preset_id=ev.preset_id,
            customized=True,
            quantity=1,
            unit_price_cents=sub,
            subtotal_cents=sub,
            shipping_cents=ship,
            total_cents=tot,
            vat_cents=vat,
            language=parent["language"],
            customer_name=parent["customer_name"],
            customer_email=parent["customer_email"],
            street=parent["street"],
            house_number=parent["house_number"],
            postal_code=parent["postal_code"],
            city=parent["city"],
            country=parent["country"],
            state=parent["state"],
            order_type=reprint_type,
            parent_order_id=parent["order_id"],
            initial_status="paid" if is_free else "pending_payment",
            initial_render_status="queued" if is_free else "none",
        )
        checkout_url = None
        if is_free:
            worker.notify()
        else:
            redirect_url = cfg.absolute_url(f"/orders/{child['order_id']}?token={child['public_token']}")
            payment = await mollie.create_payment(
                amount_cents=child["total_cents"],
                description=f"{cfg.shop_company_name} Reprint {child['order_id']}",
                redirect_url=redirect_url,
                webhook_url=cfg.webhook_url(),
                metadata={
                    "order_id": child["order_id"],
                    "parent_order_id": parent["order_id"],
                    "order_type": reprint_type,
                },
                **_mollie_checkout_options(child["country"], child["language"]),
                idempotency_key=f"reprint-{child['order_id']}-{uuid.uuid4().hex[:8]}",
            )
            store.set_mollie_payment_id(child["order_id"], payment["id"])
            checkout_url = payment["checkout_url"]

        return JSONResponse(
            {
                "order_id": child["order_id"],
                "parent_order_id": parent["order_id"],
                "order_type": reprint_type,
                "status": child["status"],
                "total_cents": child["total_cents"],
                "checkout_url": checkout_url,
            }
        )

    @router.get("/admin/orders/{order_id}/packing-slip", response_class=HTMLResponse)
    async def admin_packing_slip(
        order_id: str,
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        order = store.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        return HTMLResponse(admin_views.render_packing_slip(order, cfg))

    @router.get("/admin/orders/{order_id}/files/{filename}")
    async def admin_download_file(
        order_id: str,
        filename: str,
        _user: str = Depends(require_admin),
    ) -> FileResponse:
        order = store.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        items = domain.order_items(order)
        allowed = {f"{order_id}.stl", f"{order_id}.scad", f"{order_id}.json"}
        for idx, it in enumerate(items, start=1):
            stem = domain.artifact_stem(order_id, int(it.get("item_index", idx)), len(items))
            allowed.update({f"{stem}.stl", f"{stem}.scad", f"{stem}.json"})
        if filename not in allowed:
            raise HTTPException(status_code=404, detail="File not found.")
        target = worker.order_artifacts_dir(order_id) / filename
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Production file not yet rendered.")
        media = "model/stl" if filename.endswith(".stl") else "text/plain; charset=utf-8"
        return FileResponse(target, media_type=media, filename=filename)

    @router.get("/api/worker/orders")
    async def worker_list_orders(
        limit: int = 50,
        _actor: str = Depends(require_worker),
    ) -> JSONResponse:
        orders = store.list_paid_orders(limit=limit)
        items = []
        for o in orders:
            line_items = domain.order_items(o)
            item_summaries = []
            for idx, li in enumerate(line_items, start=1):
                li_cfg = domain.config_from_dict(li["config"])
                li_top, li_bot = domain.describe_ends_bilingual(li_cfg, lang="nl")
                item_summaries.append(
                    {
                        "item_index": int(li.get("item_index", idx)),
                        "quantity": int(li.get("quantity", 1)),
                        "preset_id": li.get("preset_id"),
                        "customized": bool(li.get("customized", False)),
                        "top_summary": li_top,
                        "bottom_summary": li_bot,
                    }
                )
            first_top = item_summaries[0]["top_summary"]
            first_bot = item_summaries[0]["bottom_summary"]
            items.append(
                {
                    "order_id": o["order_id"],
                    "status": o["status"],
                    "order_type": o["order_type"],
                    "render_status": o["render_status"],
                    "render_error": o["render_error"],
                    "customer_name": o["customer_name"],
                    "city": o["city"],
                    "quantity": o["quantity"],
                    "item_count": len(item_summaries),
                    "items": item_summaries,
                    "total_cents": o["total_cents"],
                    "preset_id": o["preset_id"],
                    "customized": o["customized"],
                    "top_summary": first_top,
                    "bottom_summary": first_bot,
                    "paid_at": o["paid_at"],
                    "created_at": o["created_at"],
                }
            )
        return JSONResponse({"orders": items})

    @router.get("/api/worker/render-jobs/next")
    async def worker_next_render_job(
        force_order_id: str = "",
        item_index: int = 0,
        stale_seconds: int = 45,
        _actor: str = Depends(require_worker),
    ) -> JSONResponse:
        order: dict[str, Any] | None = None
        if force_order_id.strip():
            order = store.get_order(force_order_id.strip())
        else:
            candidates = store.list_remote_render_candidates(
                stale_queued_seconds=max(0, min(stale_seconds, 3600))
            )
            order = candidates[0] if candidates else None
        if order is None:
            return JSONResponse({"job": None})

        line_items = domain.order_items(order)
        if item_index > 0:
            picked = next(
                (li for li in line_items if int(li.get("item_index", 1)) == item_index),
                line_items[0],
            )
        else:
            picked = next(
                (li for li in line_items if li.get("render_status") != "ready"),
                line_items[0],
            )
        picked_idx = int(picked.get("item_index", 1))
        stem = domain.artifact_stem(order["order_id"], picked_idx, len(line_items))
        parsed_cfg = domain.config_from_dict(picked["config"])
        scad_text = domain.render_scad_source(parsed_cfg)
        return JSONResponse(
            {
                "job": {
                    "order_id": order["order_id"],
                    "item_index": picked_idx,
                    "item_count": len(line_items),
                    "artifact_stem": stem,
                    "render_status": order["render_status"],
                    "render_error": order["render_error"],
                    "fingerprint": domain.scad_cache_key(parsed_cfg)[:8],
                    "scad_text": scad_text,
                    "config": picked["config"],
                }
            }
        )

    @router.post("/api/worker/render-jobs/{order_id}/upload")
    async def worker_upload_stl(
        order_id: str,
        request: Request,
        item_index: int = 1,
        _actor: str = Depends(require_worker),
    ) -> JSONResponse:
        order = store.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found.")
        raw = await request.body()
        if not raw or len(raw) > 50_000_000:
            raise HTTPException(status_code=400, detail="Invalid STL payload size.")
        try:
            triangles = generate.verify_binary_stl(raw)
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        line_items = domain.order_items(order)
        picked = next(
            (li for li in line_items if int(li.get("item_index", 1)) == int(item_index)),
            None,
        )
        if picked is None:
            raise HTTPException(status_code=404, detail=f"Item {item_index} not found in order.")

        picked_idx = int(picked.get("item_index", 1))
        stem = domain.artifact_stem(order_id, picked_idx, len(line_items))
        parsed_cfg = domain.config_from_dict(picked["config"])
        scad_text = domain.render_scad_source(parsed_cfg)
        fp = domain.scad_cache_key(parsed_cfg)[:8]
        watermarked = generate.apply_stl_watermark(
            raw, source=f"ORD:{stem}", fingerprint=fp
        )

        out_dir = worker.order_artifacts_dir(order_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{stem}.scad").write_text(scad_text, encoding="utf-8")
        (out_dir / f"{stem}.json").write_text(
            json.dumps(
                {
                    "order_id": order_id,
                    "item_index": picked_idx,
                    "item_count": len(line_items),
                    "preset_id": picked.get("preset_id"),
                    "customized": picked.get("customized", False),
                    "config": picked["config"],
                    "config_url": picked.get("config_url", ""),
                    "material": picked.get("material", "PETG"),
                    "quantity": picked.get("quantity", 1),
                    "language": order["language"],
                    "rendered_by": "home-worker",
                },
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        (out_dir / f"{stem}.stl").write_bytes(watermarked)
        all_ready = store.mark_item_render_ready(order_id, picked_idx)
        logger.info(
            "Accepted remote-rendered STL for %s item %d/%d (%d triangles, order_ready=%s)",
            order_id,
            picked_idx,
            len(line_items),
            triangles,
            all_ready,
        )
        return JSONResponse(
            {
                "ok": True,
                "order_id": order_id,
                "item_index": picked_idx,
                "artifact_stem": stem,
                "triangles": triangles,
                "render_status": "ready" if all_ready else "queued",
            }
        )

    app.include_router(router)
    return app


app = create_app()
