"""FastAPI application for the Vacuum Adapter Shop (Slices 3, 4, and 5)."""

from __future__ import annotations

import logging
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

import generate
from shop import admin_views, domain, legal_views
from shop.config import ROOT, Settings
from shop.db import OrderStore
from shop.mailer import Mailer
from shop.mollie import MollieClient, MollieError
from shop.worker import PublicStlService, RateLimitExceeded, RenderWorker, StlRenderer

security = HTTPBasic()
logger = logging.getLogger("vacuum_shop")


class OrderCreateRequest(BaseModel):
    configuration: dict[str, Any]
    quantity: int = 1
    customer_name: str
    customer_email: str
    street: str
    house_number: str
    postal_code: str
    city: str


def create_app(
    settings: Settings | None = None,
    *,
    mollie_client: MollieClient | None = None,
    mailer: Mailer | None = None,
    stl_renderer: StlRenderer | None = None,
) -> FastAPI:
    cfg = settings or Settings.from_env()
    store = OrderStore(cfg.db_path)
    mollie = mollie_client or MollieClient(cfg.mollie_api_key)
    mail = mailer or Mailer(cfg)
    worker = RenderWorker(store, cfg, stl_renderer=stl_renderer)
    public_stl = PublicStlService(cfg, stl_renderer=stl_renderer)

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

    router = APIRouter(prefix=cfg.base_path)

    def require_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
        if not cfg.verify_admin_credentials(credentials.username, credentials.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid workshop admin credentials.",
                headers={"WWW-Authenticate": "Basic"},
            )
        return credentials.username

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
                worker.notify()
                try:
                    provider = await mail.send_order_confirmation(order)
                    logger.info("Sent confirmation email for %s via %s", order["order_id"], provider)
                except Exception:  # noqa: BLE001
                    logger.exception("Failed to send confirmation email for %s", order["order_id"])
                try:
                    await mail.send_workshop_new_order_alert(order)
                except Exception:  # noqa: BLE001
                    logger.exception("Failed to send workshop alert email for %s", order["order_id"])
            return order
        if p_status in ("canceled", "expired", "failed"):
            store.mark_terminal_unpaid(payment_id, p_status)
        return store.get_order_by_payment_id(payment_id)

    @router.get("/", response_class=HTMLResponse)
    async def index_page() -> HTMLResponse:
        return HTMLResponse(generate.build_page(seller=cfg.seller_dict()))

    if cfg.base_path:
        router.add_api_route("", index_page, methods=["GET"], response_class=HTMLResponse)

    @router.get("/contact", response_class=HTMLResponse)
    async def contact_page(lang: str = "nl") -> HTMLResponse:
        return HTMLResponse(legal_views.render_contact_page(cfg, lang))

    @router.get("/voorwaarden", response_class=HTMLResponse)
    @router.get("/terms", response_class=HTMLResponse)
    async def terms_page(lang: str = "nl") -> HTMLResponse:
        return HTMLResponse(legal_views.render_terms_page(cfg, lang))

    @router.get("/retour-en-pasgarantie", response_class=HTMLResponse)
    @router.get("/returns", response_class=HTMLResponse)
    async def returns_page(lang: str = "nl") -> HTMLResponse:
        return HTMLResponse(legal_views.render_returns_page(cfg, lang))

    @router.get("/privacy", response_class=HTMLResponse)
    async def privacy_page(lang: str = "nl") -> HTMLResponse:
        return HTMLResponse(legal_views.render_privacy_page(cfg, lang))

    @router.get("/favicon.ico", include_in_schema=False)
    async def favicon_ico() -> FileResponse:
        target = (ROOT / "static" / "favicon.ico").resolve()
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Favicon not found.")
        return FileResponse(target, media_type="image/x-icon")

    @router.get("/apple-touch-icon.png", include_in_schema=False)
    async def apple_touch_icon() -> FileResponse:
        target = (ROOT / "static" / "apple-touch-icon.png").resolve()
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Icon not found.")
        return FileResponse(target, media_type="image/png")

    @router.get("/static/{file_path:path}")
    async def static_asset(file_path: str) -> FileResponse:
        static_root = (ROOT / "static").resolve()
        target = (static_root / file_path).resolve()
        if not str(target).startswith(str(static_root)) or not target.is_file():
            raise HTTPException(status_code=404, detail="Asset not found.")
        return FileResponse(target)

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

    @router.post("/api/evaluate")
    async def api_evaluate(payload: dict[str, Any]) -> JSONResponse:
        quantity = int(payload.get("quantity", 1))
        config = domain.config_from_dict(payload.get("configuration", payload))
        result = domain.evaluate(config, quantity=quantity)
        return JSONResponse(result.to_dict())

    @router.post("/api/stl")
    async def api_free_stl(request: Request) -> Response:
        payload = await request.json()
        config = domain.config_from_dict(payload.get("configuration", payload))
        client_ip = request.client.host if request.client else "unknown"
        try:
            stl_bytes = await public_stl.render_or_cached(config, client_ip=client_ip)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RateLimitExceeded as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return Response(
            content=stl_bytes,
            media_type="model/stl",
            headers={"Content-Disposition": 'attachment; filename="adapter.stl"'},
        )

    @router.post("/api/orders")
    async def api_create_order(body: OrderCreateRequest) -> JSONResponse:
        config = domain.config_from_dict(body.configuration)
        evaluation = domain.evaluate(config, quantity=body.quantity)
        errors = list(evaluation.errors)
        errors.extend(
            domain.validate_nl_address(
                body.customer_name,
                body.customer_email,
                body.street,
                body.house_number,
                body.postal_code,
                body.city,
                lang=config.lang,
            )
        )
        if errors:
            raise HTTPException(status_code=422, detail=errors)

        p = evaluation.pricing
        order = store.create_order(
            config_dict=config.to_dict(),
            config_url=evaluation.url_query,
            preset_id=evaluation.preset_id,
            customized=evaluation.customized,
            quantity=p.quantity,
            unit_price_cents=p.first_unit_cents,
            subtotal_cents=p.subtotal_cents,
            shipping_cents=p.shipping_cents,
            total_cents=p.total_cents,
            vat_cents=p.vat_cents,
            language=config.lang,
            customer_name=body.customer_name.strip(),
            customer_email=body.customer_email.strip(),
            street=body.street.strip(),
            house_number=body.house_number.strip(),
            postal_code=body.postal_code.strip().upper(),
            city=body.city.strip(),
        )
        redirect_url = cfg.absolute_url(f"/orders/{order['order_id']}?token={order['public_token']}")
        locale = "en_NL" if config.lang == "en" else "nl_NL"
        try:
            payment = await mollie.create_ideal_payment(
                amount_cents=order["total_cents"],
                description=f"{cfg.shop_company_name} Adapter {order['order_id']}",
                redirect_url=redirect_url,
                webhook_url=cfg.webhook_url(),
                metadata={"order_id": order["order_id"], "order_type": "initial"},
                locale=locale,
                idempotency_key=f"order-{order['order_id']}-{uuid.uuid4().hex[:8]}",
            )
        except MollieError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        store.set_mollie_payment_id(order["order_id"], payment["id"])
        return JSONResponse(
            {
                "order_id": order["order_id"],
                "public_token": order["public_token"],
                "mollie_payment_id": payment["id"],
                "checkout_url": payment["checkout_url"],
                "total_cents": order["total_cents"],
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
        flash: str = "",
        _user: str = Depends(require_admin),
    ) -> HTMLResponse:
        orders = store.list_orders(status_filter=status)
        return HTMLResponse(admin_views.render_admin_dashboard(orders, status, cfg, flash=flash))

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
        _user: str = Depends(require_admin),
    ) -> JSONResponse:
        parent = store.get_order(order_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent order not found.")
        cfg_dict = dict(parent["config"])
        if new_bottom_diameter.strip():
            cfg_dict["bottom_diameter"] = float(new_bottom_diameter.strip())
        new_cfg = domain.config_from_dict(cfg_dict)
        ev = domain.evaluate(new_cfg, quantity=1)
        if not ev.valid:
            raise HTTPException(status_code=422, detail=ev.errors)

        sub, ship, tot, vat = domain.calculate_reprint_pricing(reprint_type)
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
            locale = "en_NL" if child["language"] == "en" else "nl_NL"
            payment = await mollie.create_ideal_payment(
                amount_cents=child["total_cents"],
                description=f"{cfg.shop_company_name} Reprint {child['order_id']}",
                redirect_url=redirect_url,
                webhook_url=cfg.webhook_url(),
                metadata={
                    "order_id": child["order_id"],
                    "parent_order_id": parent["order_id"],
                    "order_type": reprint_type,
                },
                locale=locale,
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
        allowed = {f"{order_id}.stl", f"{order_id}.scad", f"{order_id}.json"}
        if filename not in allowed:
            raise HTTPException(status_code=404, detail="File not found.")
        target = worker.order_artifacts_dir(order_id) / filename
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Production file not yet rendered.")
        media = "model/stl" if filename.endswith(".stl") else "text/plain; charset=utf-8"
        return FileResponse(target, media_type=media, filename=filename)

    app.include_router(router)
    return app


app = create_app()
