"""SQLite (WAL mode) immutable Orders store and restart-safe render job queue."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from shop.domain import DISCOUNT_KINDS, check_discount_usable, normalize_discount_code

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS order_sequences (
    year INTEGER PRIMARY KEY,
    last_seq INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    public_token TEXT NOT NULL UNIQUE,
    parent_order_id TEXT NULL REFERENCES orders(order_id),
    order_type TEXT NOT NULL DEFAULT 'initial',
    status TEXT NOT NULL DEFAULT 'pending_payment',
    render_status TEXT NOT NULL DEFAULT 'none',
    render_attempts INTEGER NOT NULL DEFAULT 0,
    render_error TEXT NULL,
    preset_id TEXT NULL,
    customized INTEGER NOT NULL DEFAULT 0,
    config_json TEXT NOT NULL,
    config_url TEXT NOT NULL,
    items_json TEXT NULL,
    material TEXT NOT NULL DEFAULT 'PETG',
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price_cents INTEGER NOT NULL,
    subtotal_cents INTEGER NOT NULL,
    shipping_cents INTEGER NOT NULL,
    total_cents INTEGER NOT NULL,
    vat_cents INTEGER NOT NULL,
    language TEXT NOT NULL DEFAULT 'nl',
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    street TEXT NOT NULL,
    house_number TEXT NOT NULL,
    postal_code TEXT NOT NULL,
    city TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'NL',
    state TEXT NOT NULL DEFAULT '',
    mollie_payment_id TEXT NULL UNIQUE,
    tracking_code TEXT NULL,
    paid_at TEXT NULL,
    posted_at TEXT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_render_status ON orders(render_status);
CREATE INDEX IF NOT EXISTS idx_orders_mollie_id ON orders(mollie_payment_id);

CREATE TABLE IF NOT EXISTS adapter_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    event_type TEXT NOT NULL,
    visitor_id TEXT NULL,
    session_id TEXT NULL,
    ip_address TEXT NOT NULL,
    user_agent TEXT NULL,
    device_type TEXT NOT NULL DEFAULT 'desktop',
    referrer TEXT NULL,
    language TEXT NOT NULL DEFAULT 'nl',
    actor_name TEXT NULL,
    actor_email TEXT NULL,
    order_id TEXT NULL,
    preset_id TEXT NULL,
    customized INTEGER NOT NULL DEFAULT 0,
    top_style TEXT NOT NULL DEFAULT 'tube',
    top_diameter REAL NULL,
    top_measurement TEXT NULL,
    bottom_diameter REAL NULL,
    bottom_measurement TEXT NULL,
    angle REAL NOT NULL DEFAULT 0,
    alignment TEXT NOT NULL DEFAULT 'center',
    stopper_side TEXT NOT NULL DEFAULT 'none',
    wall_thickness REAL NOT NULL DEFAULT 2.5,
    quantity INTEGER NOT NULL DEFAULT 1,
    spec_signature TEXT NOT NULL,
    config_json TEXT NOT NULL,
    config_url TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_created_at ON adapter_events(created_at);
CREATE INDEX IF NOT EXISTS idx_events_type ON adapter_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_ip ON adapter_events(ip_address);
CREATE INDEX IF NOT EXISTS idx_events_spec ON adapter_events(spec_signature);
CREATE INDEX IF NOT EXISTS idx_events_order ON adapter_events(order_id);

CREATE TABLE IF NOT EXISTS admin_login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    ip_address TEXT NOT NULL,
    username TEXT NULL,
    outcome TEXT NOT NULL,
    path TEXT NOT NULL,
    user_agent TEXT NULL,
    device_type TEXT NOT NULL DEFAULT 'desktop',
    locked_until TEXT NULL
);

CREATE INDEX IF NOT EXISTS idx_login_attempts_created ON admin_login_attempts(created_at);
CREATE INDEX IF NOT EXISTS idx_login_attempts_ip ON admin_login_attempts(ip_address);
CREATE INDEX IF NOT EXISTS idx_login_attempts_outcome ON admin_login_attempts(outcome);

CREATE TABLE IF NOT EXISTS admin_ip_blocks (
    ip_address TEXT PRIMARY KEY,
    failed_count INTEGER NOT NULL,
    blocked_at TEXT NOT NULL,
    blocked_until TEXT NOT NULL,
    last_username TEXT NULL
);

CREATE TABLE IF NOT EXISTS contact_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    ip_address TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'nl',
    topic TEXT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    country TEXT NULL,
    model_or_order TEXT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    is_spam INTEGER NOT NULL DEFAULT 0,
    spam_reason TEXT NULL
);

CREATE INDEX IF NOT EXISTS idx_contact_created ON contact_messages(created_at);
CREATE INDEX IF NOT EXISTS idx_contact_ip ON contact_messages(ip_address);
CREATE INDEX IF NOT EXISTS idx_contact_status ON contact_messages(status, is_spam);

CREATE TABLE IF NOT EXISTS tool_models (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand TEXT NOT NULL,
    model_number TEXT NOT NULL,
    description_nl TEXT NOT NULL DEFAULT '',
    description_en TEXT NOT NULL DEFAULT '',
    diameter_mm REAL NOT NULL,
    measurement TEXT NOT NULL CHECK(measurement IN ('inner', 'outer')),
    length_mm INTEGER NOT NULL DEFAULT 28,
    notes TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(brand, model_number)
);

CREATE INDEX IF NOT EXISTS idx_tool_models_brand ON tool_models(brand, model_number);
CREATE INDEX IF NOT EXISTS idx_tool_models_active ON tool_models(active);

CREATE TABLE IF NOT EXISTS discount_codes (
    code TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN ('amount', 'percent', 'shipping')),
    value INTEGER NOT NULL DEFAULT 0,
    min_subtotal_cents INTEGER NOT NULL DEFAULT 0,
    max_uses INTEGER NULL,
    expires_on TEXT NULL,
    note TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

# An open payment reserves its discount code for this long, unless Mollie reports it ended sooner.
DISCOUNT_HOLD_MINUTES = 60
# No 0/O or 1/I, so a printed gift code can be typed over without mistakes.
DISCOUNT_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def build_spec_signature(cfg: dict[str, Any]) -> str:
    """Build a normalized human-readable market demand key for an adapter configuration."""
    top_style = str(cfg.get("top_style") or "tube")
    if top_style == "cleantec":
        top_part = "CLEANTEC D27"
    elif top_style == "dyson":
        top_part = "Dyson V6"
    else:
        td = cfg.get("top_diameter")
        tm = "in" if cfg.get("top_measurement") == "inner" else "out"
        top_part = f"Ø{float(td):.1f} {tm}" if td is not None else "Tube ?"

    bd = cfg.get("bottom_diameter")
    bm = "in" if cfg.get("bottom_measurement") == "inner" else "out"
    bot_part = f"Ø{float(bd):.1f} {bm}" if bd is not None else "Ø?"

    extras: list[str] = []
    angle = float(cfg.get("angle") or 0)
    if abs(angle) > 1e-6:
        extras.append(f"{angle:g}°")
    if cfg.get("alignment") == "edge":
        extras.append("edge")
    stopper = str(cfg.get("stopper_side") or "none")
    if stopper != "none":
        extras.append(f"stop:{stopper}")
    suffix = f" ({', '.join(extras)})" if extras else ""
    return f"{top_part} → {bot_part}{suffix}"


def _opt_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


class OrderStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._tx() as conn:
            conn.executescript(SCHEMA_SQL)
            cols = {row[1] for row in conn.execute("PRAGMA table_info(orders)").fetchall()}
            if "items_json" not in cols:
                conn.execute("ALTER TABLE orders ADD COLUMN items_json TEXT NULL")
            if "country" not in cols:
                conn.execute("ALTER TABLE orders ADD COLUMN country TEXT NOT NULL DEFAULT 'NL'")
            if "state" not in cols:
                conn.execute("ALTER TABLE orders ADD COLUMN state TEXT NOT NULL DEFAULT ''")
            if "discount_code" not in cols:
                conn.execute("ALTER TABLE orders ADD COLUMN discount_code TEXT NULL")
            if "discount_cents" not in cols:
                conn.execute("ALTER TABLE orders ADD COLUMN discount_cents INTEGER NOT NULL DEFAULT 0")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_discount_code ON orders(discount_code)")
            self._backfill_events_if_empty(conn)
            self._seed_tool_models_if_empty(conn)

    def _seed_tool_models_if_empty(self, conn: sqlite3.Connection) -> None:
        """Populate tool_models with verified OEM diameters once on first boot."""
        count = conn.execute("SELECT COUNT(*) FROM tool_models").fetchone()[0]
        if count > 0:
            return
        from shop.models_seed import DEFAULT_TOOL_MODELS

        now = _now_iso()
        for item in DEFAULT_TOOL_MODELS:
            conn.execute(
                """
                INSERT OR IGNORE INTO tool_models (
                    brand, model_number, description_nl, description_en,
                    diameter_mm, measurement, length_mm, notes, active,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    str(item["brand"]).strip(),
                    str(item["model_number"]).strip(),
                    str(item.get("description_nl", "")).strip(),
                    str(item.get("description_en", "")).strip(),
                    float(item["diameter_mm"]),
                    str(item["measurement"]).strip(),
                    int(item.get("length_mm", 28)),
                    str(item.get("notes", "")).strip(),
                    now,
                    now,
                ),
            )

    def _backfill_events_if_empty(self, conn: sqlite3.Connection) -> None:
        """Seed adapter_events from pre-existing orders once so Market Activity is useful immediately."""
        ev_count = conn.execute("SELECT COUNT(*) FROM adapter_events").fetchone()[0]
        if ev_count > 0:
            return
        rows = conn.execute("SELECT * FROM orders ORDER BY created_at ASC").fetchall()
        for row in rows:
            order = self._row_to_dict(row)
            if not order:
                continue
            for it in order["items"]:
                cfg = it["config"]
                spec_sig = build_spec_signature(cfg)
                params = (
                    order["created_at"],
                    "order_created",
                    None,
                    None,
                    "(historical)",
                    None,
                    "desktop",
                    None,
                    order["language"],
                    order["customer_name"],
                    order["customer_email"],
                    order["order_id"],
                    it.get("preset_id"),
                    int(bool(it.get("customized", False))),
                    str(cfg.get("top_style") or "tube"),
                    _opt_float(cfg.get("top_diameter")) if cfg.get("top_style") == "tube" else None,
                    str(cfg.get("top_measurement") or "") if cfg.get("top_style") == "tube" else None,
                    _opt_float(cfg.get("bottom_diameter")),
                    str(cfg.get("bottom_measurement") or ""),
                    float(cfg.get("angle") or 0),
                    str(cfg.get("alignment") or "center"),
                    str(cfg.get("stopper_side") or "none"),
                    float(cfg.get("wall_thickness") or 2.5),
                    int(it.get("quantity", 1)),
                    spec_sig,
                    json.dumps(cfg, sort_keys=True),
                    str(it.get("config_url") or order["config_url"]),
                )
                conn.execute(
                    """
                    INSERT INTO adapter_events (
                        created_at, event_type, visitor_id, session_id, ip_address,
                        user_agent, device_type, referrer, language, actor_name,
                        actor_email, order_id, preset_id, customized, top_style,
                        top_diameter, top_measurement, bottom_diameter, bottom_measurement,
                        angle, alignment, stopper_side, wall_thickness, quantity,
                        spec_signature, config_json, config_url
                    ) VALUES (
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?
                    )
                    """,
                    params,
                )
                if order["status"] in ("paid", "printing", "posted", "reprint"):
                    paid_params = (order["paid_at"] or order["created_at"], "order_paid") + params[2:]
                    conn.execute(
                        """
                        INSERT INTO adapter_events (
                            created_at, event_type, visitor_id, session_id, ip_address,
                            user_agent, device_type, referrer, language, actor_name,
                            actor_email, order_id, preset_id, customized, top_style,
                            top_diameter, top_measurement, bottom_diameter, bottom_measurement,
                            angle, alignment, stopper_side, wall_thickness, quantity,
                            spec_signature, config_json, config_url
                        ) VALUES (
                            ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?,
                            ?, ?, ?, ?,
                            ?, ?, ?, ?, ?,
                            ?, ?, ?
                        )
                        """,
                        paid_params,
                    )

    def _row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        data = dict(row)
        data["customized"] = bool(data["customized"])
        data["config"] = json.loads(data["config_json"])
        raw_items_json = data.get("items_json")
        if raw_items_json:
            items = json.loads(raw_items_json)
        else:
            items = [
                {
                    "item_index": 1,
                    "preset_id": data["preset_id"],
                    "customized": data["customized"],
                    "config": data["config"],
                    "config_url": data["config_url"],
                    "material": data["material"],
                    "quantity": data["quantity"],
                    "unit_price_cents": data["unit_price_cents"],
                    "subtotal_cents": data["subtotal_cents"],
                    "render_status": data["render_status"],
                }
            ]
        data["items"] = items
        data["item_count"] = len(items)
        return data

    def _next_order_id(self, conn: sqlite3.Connection, parent_order_id: str | None) -> str:
        if parent_order_id:
            base = parent_order_id.split("-R")[0]
            existing = conn.execute(
                "SELECT COUNT(*) FROM orders WHERE parent_order_id = ? OR order_id LIKE ?",
                (parent_order_id, f"{base}-R%"),
            ).fetchone()[0]
            return f"{base}-R{existing + 1}"
        year = datetime.now(timezone.utc).year
        row = conn.execute(
            "SELECT last_seq FROM order_sequences WHERE year = ?", (year,)
        ).fetchone()
        next_seq = 1 if row is None else int(row[0]) + 1
        conn.execute(
            "INSERT INTO order_sequences(year, last_seq) VALUES (?, ?) "
            "ON CONFLICT(year) DO UPDATE SET last_seq = excluded.last_seq",
            (year, next_seq),
        )
        return f"VAC-{year}-{next_seq:04d}"

    def create_order(
        self,
        *,
        config_dict: dict[str, Any],
        config_url: str,
        preset_id: str | None,
        customized: bool,
        quantity: int,
        unit_price_cents: int,
        subtotal_cents: int,
        shipping_cents: int,
        total_cents: int,
        vat_cents: int,
        language: str,
        customer_name: str,
        customer_email: str,
        street: str,
        house_number: str,
        postal_code: str,
        city: str,
        country: str = "NL",
        state: str = "",
        order_type: str = "initial",
        parent_order_id: str | None = None,
        initial_status: str = "pending_payment",
        initial_render_status: str = "none",
        items: list[dict[str, Any]] | None = None,
        discount_code: str | None = None,
        discount_cents: int = 0,
    ) -> dict[str, Any]:
        """Insert an order. Raises domain.DiscountError if its discount code was just used up."""
        now = _now_iso()
        token = secrets.token_urlsafe(24)
        paid_at = now if initial_status == "paid" else None
        serialized_items: str | None = None
        if items:
            normalized_items = []
            for idx, it in enumerate(items, start=1):
                entry = dict(it)
                entry["item_index"] = int(entry.get("item_index", idx))
                entry["render_status"] = initial_render_status
                normalized_items.append(entry)
            serialized_items = json.dumps(normalized_items, sort_keys=True)
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            if discount_code:
                # Re-check under the write lock so two buyers cannot both take the last use.
                check_discount_usable(self._discount_row(conn, discount_code), language)
            order_id = self._next_order_id(conn, parent_order_id)
            conn.execute(
                """
                INSERT INTO orders (
                    order_id, public_token, parent_order_id, order_type, status,
                    render_status, preset_id, customized, config_json, config_url, items_json,
                    material, quantity, unit_price_cents, subtotal_cents, shipping_cents,
                    total_cents, vat_cents, language, customer_name, customer_email,
                    street, house_number, postal_code, city, paid_at, created_at, updated_at,
                    discount_code, discount_cents, country, state
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    'PETG', ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?
                )
                """,
                (
                    order_id, token, parent_order_id, order_type, initial_status,
                    initial_render_status, preset_id, int(customized),
                    json.dumps(config_dict, sort_keys=True), config_url, serialized_items,
                    quantity, unit_price_cents, subtotal_cents, shipping_cents,
                    total_cents, vat_cents, language, customer_name, customer_email,
                    street, house_number, postal_code, city, paid_at, now, now,
                    discount_code, discount_cents, country, state,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            return self._row_to_dict(row)  # type: ignore[return-value]
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def mark_payment_not_started(self, order_id: str) -> None:
        """Close an order whose Mollie payment could not be created, which frees its discount code."""
        with self._tx() as conn:
            conn.execute(
                "UPDATE orders SET status = 'failed', updated_at = ? "
                "WHERE order_id = ? AND status = 'pending_payment' AND mollie_payment_id IS NULL",
                (_now_iso(), order_id),
            )

    def set_mollie_payment_id(self, order_id: str, payment_id: str) -> None:
        with self._tx() as conn:
            conn.execute(
                "UPDATE orders SET mollie_payment_id = ?, updated_at = ? WHERE order_id = ?",
                (payment_id, _now_iso(), order_id),
            )

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        with self._tx() as conn:
            row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            return self._row_to_dict(row)

    def get_order_by_payment_id(self, payment_id: str) -> dict[str, Any] | None:
        with self._tx() as conn:
            row = conn.execute(
                "SELECT * FROM orders WHERE mollie_payment_id = ?", (payment_id,)
            ).fetchone()
            return self._row_to_dict(row)

    def list_orders(self, status_filter: str | None = None, search_query: str = "") -> list[dict[str, Any]]:
        with self._tx() as conn:
            clauses: list[str] = []
            params: list[Any] = []
            if status_filter == "render_failed":
                clauses.append("render_status = 'failed'")
            elif status_filter == "reprint":
                clauses.append("(order_type != 'initial' OR status = 'reprint')")
            elif status_filter and status_filter != "all":
                clauses.append("status = ?")
                params.append(status_filter)
            q = (search_query or "").strip()
            if q:
                like = f"%{q}%"
                clauses.append(
                    "(order_id LIKE ? OR customer_name LIKE ? OR customer_email LIKE ? "
                    "OR city LIKE ? OR postal_code LIKE ? OR COALESCE(preset_id, '') LIKE ? "
                    "OR config_json LIKE ? OR COALESCE(items_json, '') LIKE ? OR COALESCE(discount_code, '') LIKE ?)"
                )
                params.extend([like] * 9)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(
                f"SELECT * FROM orders {where} ORDER BY created_at DESC",
                params,
            ).fetchall()
            orders = [self._row_to_dict(r) for r in rows]  # type: ignore[misc]
            if orders:
                oids = [o["order_id"] for o in orders]
                placeholders = ",".join("?" for _ in oids)
                ip_rows = conn.execute(
                    f"SELECT order_id, ip_address FROM adapter_events "
                    f"WHERE order_id IN ({placeholders}) AND ip_address != '(historical)' "
                    f"ORDER BY id DESC",
                    oids,
                ).fetchall()
                ip_map: dict[str, str] = {}
                for ir in ip_rows:
                    if ir["order_id"] not in ip_map:
                        ip_map[ir["order_id"]] = ir["ip_address"]
                for o in orders:
                    o["client_ip"] = ip_map.get(o["order_id"])
            return orders

    def mark_paid_idempotent(self, mollie_payment_id: str, paid_at: str | None = None) -> tuple[bool, dict[str, Any] | None]:
        """Atomically transition an order to paid & queue its Production File render.

        Returns (transitioned_now, order_dict). Downstream side effects (confirmation email,
        worker wakeup) must ONLY run when transitioned_now is True.
        """
        now = _now_iso()
        paid_ts = paid_at or now
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                """
                UPDATE orders
                SET status = 'paid',
                    render_status = CASE WHEN render_status = 'none' THEN 'queued' ELSE render_status END,
                    paid_at = COALESCE(paid_at, ?),
                    updated_at = ?
                WHERE mollie_payment_id = ?
                  AND status NOT IN ('paid', 'printing', 'posted', 'reprint')
                """,
                (paid_ts, now, mollie_payment_id),
            )
            transitioned = cur.rowcount == 1
            row = conn.execute(
                "SELECT * FROM orders WHERE mollie_payment_id = ?", (mollie_payment_id,)
            ).fetchone()
            if transitioned and row is not None and row["items_json"]:
                items = json.loads(row["items_json"])
                for it in items:
                    if it.get("render_status", "none") == "none":
                        it["render_status"] = "queued"
                conn.execute(
                    "UPDATE orders SET items_json = ?, updated_at = ? WHERE order_id = ?",
                    (json.dumps(items, sort_keys=True), now, row["order_id"]),
                )
                row = conn.execute(
                    "SELECT * FROM orders WHERE order_id = ?", (row["order_id"],)
                ).fetchone()
            conn.commit()
            return transitioned, self._row_to_dict(row)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def mark_terminal_unpaid(self, mollie_payment_id: str, new_status: str) -> bool:
        if new_status not in ("canceled", "expired", "failed"):
            raise ValueError(f"Invalid unpaid terminal status: {new_status}")
        with self._tx() as conn:
            cur = conn.execute(
                """
                UPDATE orders
                SET status = ?, updated_at = ?
                WHERE mollie_payment_id = ? AND status = 'pending_payment'
                """,
                (new_status, _now_iso(), mollie_payment_id),
            )
            return cur.rowcount == 1

    def update_status(
        self, order_id: str, new_status: str, tracking_code: str | None = None
    ) -> dict[str, Any] | None:
        if new_status not in ("paid", "printing", "posted", "reprint"):
            raise ValueError(f"Unsupported admin status: {new_status}")
        now = _now_iso()
        with self._tx() as conn:
            if new_status == "posted":
                conn.execute(
                    """
                    UPDATE orders
                    SET status = 'posted',
                        tracking_code = COALESCE(?, tracking_code),
                        posted_at = COALESCE(posted_at, ?),
                        updated_at = ?
                    WHERE order_id = ?
                    """,
                    (tracking_code.strip() if tracking_code else None, now, now, order_id),
                )
            else:
                conn.execute(
                    "UPDATE orders SET status = ?, updated_at = ? WHERE order_id = ?",
                    (new_status, now, order_id),
                )
            row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            return self._row_to_dict(row)

    def reset_stale_rendering_jobs(self) -> int:
        with self._tx() as conn:
            cur = conn.execute(
                "UPDATE orders SET render_status = 'queued', updated_at = ? WHERE render_status = 'rendering'",
                (_now_iso(),),
            )
            return cur.rowcount

    def requeue_render(self, order_id: str) -> dict[str, Any] | None:
        now = _now_iso()
        with self._tx() as conn:
            row = conn.execute("SELECT items_json FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            new_items_json = None
            if row is not None and row["items_json"]:
                items = json.loads(row["items_json"])
                for it in items:
                    it["render_status"] = "queued"
                new_items_json = json.dumps(items, sort_keys=True)
            conn.execute(
                """
                UPDATE orders
                SET render_status = 'queued',
                    render_attempts = 0,
                    render_error = NULL,
                    items_json = COALESCE(?, items_json),
                    updated_at = ?
                WHERE order_id = ?
                """,
                (new_items_json, now, order_id),
            )
            full = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            return self._row_to_dict(full)

    def claim_next_render_job(self, max_retries: int = 3) -> dict[str, Any] | None:
        now = _now_iso()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT order_id FROM orders
                WHERE render_status = 'queued' AND render_attempts < ?
                ORDER BY paid_at ASC, created_at ASC
                LIMIT 1
                """,
                (max_retries,),
            ).fetchone()
            if row is None:
                conn.commit()
                return None
            oid = row[0]
            conn.execute(
                """
                UPDATE orders
                SET render_status = 'rendering',
                    render_attempts = render_attempts + 1,
                    updated_at = ?
                WHERE order_id = ?
                """,
                (now, oid),
            )
            full = conn.execute("SELECT * FROM orders WHERE order_id = ?", (oid,)).fetchone()
            conn.commit()
            return self._row_to_dict(full)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def mark_render_ready(self, order_id: str) -> None:
        now = _now_iso()
        with self._tx() as conn:
            row = conn.execute("SELECT items_json FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            new_items_json = None
            if row is not None and row["items_json"]:
                items = json.loads(row["items_json"])
                for it in items:
                    it["render_status"] = "ready"
                new_items_json = json.dumps(items, sort_keys=True)
            conn.execute(
                "UPDATE orders SET render_status = 'ready', render_error = NULL, items_json = COALESCE(?, items_json), updated_at = ? WHERE order_id = ?",
                (new_items_json, now, order_id),
            )

    def mark_item_render_ready(self, order_id: str, item_index: int) -> bool:
        """Mark a single item rendered; mark overall order ready once all items are ready."""
        now = _now_iso()
        with self._tx() as conn:
            row = conn.execute(
                "SELECT items_json, render_status FROM orders WHERE order_id = ?", (order_id,)
            ).fetchone()
            if row is None:
                return False
            if not row["items_json"]:
                conn.execute(
                    "UPDATE orders SET render_status = 'ready', render_error = NULL, updated_at = ? WHERE order_id = ?",
                    (now, order_id),
                )
                return True
            items = json.loads(row["items_json"])
            for idx, it in enumerate(items, start=1):
                if int(it.get("item_index", idx)) == int(item_index):
                    it["render_status"] = "ready"
            all_ready = all(it.get("render_status") == "ready" for it in items)
            next_order_status = "ready" if all_ready else row["render_status"]
            conn.execute(
                """
                UPDATE orders
                SET items_json = ?,
                    render_status = ?,
                    render_error = CASE WHEN ? THEN NULL ELSE render_error END,
                    updated_at = ?
                WHERE order_id = ?
                """,
                (json.dumps(items, sort_keys=True), next_order_status, int(all_ready), now, order_id),
            )
            return all_ready

    def list_paid_orders(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        with self._tx() as conn:
            rows = conn.execute(
                """
                SELECT * FROM orders
                WHERE status IN ('paid', 'printing', 'posted', 'reprint')
                ORDER BY COALESCE(paid_at, created_at) DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]  # type: ignore[misc]

    def list_remote_render_candidates(self, stale_queued_seconds: int = 45) -> list[dict[str, Any]]:
        """Return paid orders whose STL failed on the live server or stayed queued too long."""
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=stale_queued_seconds)).replace(
            microsecond=0
        ).isoformat()
        with self._tx() as conn:
            rows = conn.execute(
                """
                SELECT * FROM orders
                WHERE status IN ('paid', 'printing', 'reprint')
                  AND (
                    render_status = 'failed'
                    OR (render_status = 'queued' AND updated_at <= ?)
                  )
                ORDER BY COALESCE(paid_at, created_at) ASC
                LIMIT 10
                """,
                (cutoff,),
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]  # type: ignore[misc]

    def mark_render_failed(self, order_id: str, error: str, max_retries: int = 3) -> None:
        with self._tx() as conn:
            row = conn.execute(
                "SELECT render_attempts FROM orders WHERE order_id = ?", (order_id,)
            ).fetchone()
            attempts = int(row[0]) if row else max_retries
            next_state = "queued" if attempts < max_retries else "failed"
            conn.execute(
                "UPDATE orders SET render_status = ?, render_error = ?, updated_at = ? WHERE order_id = ?",
                (next_state, error[:2000], _now_iso(), order_id),
            )

    def record_event(
        self,
        *,
        event_type: str,
        config_dict: dict[str, Any],
        config_url: str,
        ip_address: str,
        visitor_id: str | None = None,
        session_id: str | None = None,
        user_agent: str | None = None,
        device_type: str = "desktop",
        referrer: str | None = None,
        language: str = "nl",
        actor_name: str | None = None,
        actor_email: str | None = None,
        order_id: str | None = None,
        preset_id: str | None = None,
        customized: bool = False,
        quantity: int = 1,
        dedupe_window_seconds: int = 0,
    ) -> int | None:
        """Record a creator try, cart add, STL download, or order event."""
        now = _now_iso()
        spec_sig = build_spec_signature(config_dict)
        top_style = str(config_dict.get("top_style") or "tube")
        top_d = _opt_float(config_dict.get("top_diameter")) if top_style == "tube" else None
        top_m = str(config_dict.get("top_measurement") or "") if top_style == "tube" else None
        bot_d = _opt_float(config_dict.get("bottom_diameter"))
        bot_m = str(config_dict.get("bottom_measurement") or "")
        angle = float(config_dict.get("angle") or 0)
        alignment = str(config_dict.get("alignment") or "center")
        stopper_side = str(config_dict.get("stopper_side") or "none")
        wall = float(config_dict.get("wall_thickness") or 2.5)

        with self._tx() as conn:
            if dedupe_window_seconds > 0:
                cutoff = (
                    datetime.now(timezone.utc) - timedelta(seconds=dedupe_window_seconds)
                ).isoformat(timespec="seconds")
                if session_id:
                    dup = conn.execute(
                        "SELECT id FROM adapter_events WHERE event_type = ? AND session_id = ? "
                        "AND spec_signature = ? AND created_at >= ? LIMIT 1",
                        (event_type, session_id, spec_sig, cutoff),
                    ).fetchone()
                else:
                    dup = conn.execute(
                        "SELECT id FROM adapter_events WHERE event_type = ? AND ip_address = ? "
                        "AND spec_signature = ? AND created_at >= ? LIMIT 1",
                        (event_type, ip_address, spec_sig, cutoff),
                    ).fetchone()
                if dup is not None:
                    return None

            cur = conn.execute(
                """
                INSERT INTO adapter_events (
                    created_at, event_type, visitor_id, session_id, ip_address,
                    user_agent, device_type, referrer, language, actor_name,
                    actor_email, order_id, preset_id, customized, top_style,
                    top_diameter, top_measurement, bottom_diameter, bottom_measurement,
                    angle, alignment, stopper_side, wall_thickness, quantity,
                    spec_signature, config_json, config_url
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?
                )
                """,
                (
                    now,
                    event_type,
                    (visitor_id or "").strip()[:64] or None,
                    (session_id or "").strip()[:64] or None,
                    (ip_address or "unknown").strip()[:64],
                    (user_agent or "").strip()[:300] or None,
                    device_type if device_type in ("mobile", "desktop", "bot") else "desktop",
                    (referrer or "").strip()[:300] or None,
                    "en" if language == "en" else "nl",
                    (actor_name or "").strip()[:120] or None,
                    (actor_email or "").strip()[:160] or None,
                    order_id,
                    preset_id,
                    int(bool(customized)),
                    top_style,
                    top_d,
                    top_m,
                    bot_d,
                    bot_m,
                    angle,
                    alignment,
                    stopper_side,
                    wall,
                    max(1, min(99, int(quantity or 1))),
                    spec_sig,
                    json.dumps(config_dict, sort_keys=True),
                    config_url[:500],
                ),
            )
            return int(cur.lastrowid)

    def query_activity(
        self,
        *,
        days: int = 30,
        event_type: str = "all",
        top_style: str = "all",
        custom_filter: str = "all",
        preset_id: str = "",
        feature: str = "all",
        device: str = "all",
        search_query: str = "",
        group_by: str = "spec",
        limit: int = 200,
    ) -> dict[str, Any]:
        """Query filtered adapter activity with market-demand grouping and KPIs."""
        clauses: list[str] = []
        params: list[Any] = []
        if days > 0:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
            clauses.append("created_at >= ?")
            params.append(cutoff)
        if event_type and event_type != "all":
            clauses.append("event_type = ?")
            params.append(event_type)
        if top_style and top_style != "all":
            clauses.append("top_style = ?")
            params.append(top_style)
        if custom_filter == "custom":
            clauses.append("(customized = 1 OR preset_id IS NULL)")
        elif custom_filter == "preset":
            clauses.append("(customized = 0 AND preset_id IS NOT NULL)")
        if preset_id:
            if preset_id == "__custom__":
                clauses.append("preset_id IS NULL")
            else:
                clauses.append("preset_id = ?")
                params.append(preset_id)
        if feature == "angled":
            clauses.append("ABS(angle) > 0.001")
        elif feature == "stopper":
            clauses.append("stopper_side != 'none'")
        elif feature == "edge":
            clauses.append("alignment = 'edge'")
        if device in ("mobile", "desktop", "bot"):
            clauses.append("device_type = ?")
            params.append(device)
        q = (search_query or "").strip()
        if q:
            like = f"%{q}%"
            clauses.append(
                "(ip_address LIKE ? OR COALESCE(actor_name, '') LIKE ? "
                "OR COALESCE(actor_email, '') LIKE ? OR COALESCE(order_id, '') LIKE ? "
                "OR COALESCE(preset_id, '') LIKE ? OR spec_signature LIKE ? "
                "OR COALESCE(referrer, '') LIKE ? OR COALESCE(visitor_id, '') LIKE ?)"
            )
            params.extend([like] * 8)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._tx() as conn:
            rows = conn.execute(
                f"SELECT * FROM adapter_events {where} ORDER BY created_at DESC, id DESC",
                params,
            ).fetchall()
            # Build identity lookup from any known actor_name/actor_email by visitor_id or ip_address
            id_rows = conn.execute(
                "SELECT visitor_id, ip_address, actor_name, actor_email "
                "FROM adapter_events WHERE actor_email IS NOT NULL ORDER BY id DESC"
            ).fetchall()
            presets_rows = conn.execute(
                "SELECT DISTINCT preset_id FROM adapter_events WHERE preset_id IS NOT NULL ORDER BY preset_id"
            ).fetchall()

        vid_identity: dict[str, tuple[str | None, str | None]] = {}
        ip_identity: dict[str, tuple[str | None, str | None]] = {}
        for ir in id_rows:
            if ir["visitor_id"] and ir["visitor_id"] not in vid_identity:
                vid_identity[ir["visitor_id"]] = (ir["actor_name"], ir["actor_email"])
            if ir["ip_address"] and ir["ip_address"] not in ("(historical)", "unknown") and ir["ip_address"] not in ip_identity:
                ip_identity[ir["ip_address"]] = (ir["actor_name"], ir["actor_email"])

        all_events: list[dict[str, Any]] = []
        kpis = {
            "total_events": 0,
            "creator_try": 0,
            "cart_add": 0,
            "stl_download": 0,
            "order_created": 0,
            "order_paid": 0,
            "unique_ips": 0,
            "unique_visitors": 0,
        }
        ip_set: set[str] = set()
        visitor_set: set[str] = set()

        for r in rows:
            ev = dict(r)
            ev["customized"] = bool(ev["customized"])
            ev["config"] = json.loads(ev["config_json"])
            # Enrich anonymous events if same visitor or IP has a known order identity
            if not ev["actor_email"]:
                matched = None
                if ev["visitor_id"] and ev["visitor_id"] in vid_identity:
                    matched = vid_identity[ev["visitor_id"]]
                elif ev["ip_address"] in ip_identity:
                    matched = ip_identity[ev["ip_address"]]
                if matched:
                    ev["known_name"], ev["known_email"] = matched
                else:
                    ev["known_name"], ev["known_email"] = None, None
            else:
                ev["known_name"] = ev["actor_name"]
                ev["known_email"] = ev["actor_email"]

            all_events.append(ev)
            kpis["total_events"] += 1
            et = ev["event_type"]
            if et in kpis:
                kpis[et] += 1
            if ev["ip_address"] and ev["ip_address"] != "(historical)":
                ip_set.add(ev["ip_address"])
            visitor_set.add(ev["known_email"] or ev["visitor_id"] or ev["ip_address"])

        kpis["unique_ips"] = len(ip_set)
        kpis["unique_visitors"] = len(visitor_set)

        groups: list[dict[str, Any]] = []
        if group_by != "none":
            buckets: dict[str, dict[str, Any]] = {}

            def add_to_bucket(
                key: str,
                label: str,
                ev: dict[str, Any],
                *,
                subtitle: str = "",
                filter_param: tuple[str, str] | None = None,
            ) -> None:
                b = buckets.get(key)
                if b is None:
                    b = {
                        "key": key,
                        "label": label,
                        "subtitle": subtitle,
                        "total": 0,
                        "creator_try": 0,
                        "cart_add": 0,
                        "stl_download": 0,
                        "order_created": 0,
                        "order_paid": 0,
                        "total_qty": 0,
                        "ips": set(),
                        "last_seen": ev["created_at"],
                        "sample_config_url": ev["config_url"],
                        "filter_param": filter_param,
                        "top_specs": {},
                    }
                    buckets[key] = b
                b["total"] += 1
                et = ev["event_type"]
                if et in b:
                    b[et] += 1
                if et in ("cart_add", "order_created", "order_paid"):
                    b["total_qty"] += int(ev["quantity"] or 1)
                b["ips"].add(ev["known_email"] or ev["visitor_id"] or ev["ip_address"])
                if ev["created_at"] > b["last_seen"]:
                    b["last_seen"] = ev["created_at"]
                    b["sample_config_url"] = ev["config_url"]
                sig = ev["spec_signature"]
                b["top_specs"][sig] = b["top_specs"].get(sig, 0) + 1

            for ev in all_events:
                if group_by == "spec":
                    sub = ev["preset_id"] or "Custom"
                    if ev["customized"] and ev["preset_id"]:
                        sub += " (customized)"
                    add_to_bucket(
                        ev["spec_signature"],
                        ev["spec_signature"],
                        ev,
                        subtitle=sub,
                        filter_param=("q", ev["spec_signature"]),
                    )
                elif group_by == "diameter":
                    # Group by rounded 0.5 mm bottom diameter (and top tube diameter if custom tube)
                    bd = ev["bottom_diameter"]
                    if bd is not None:
                        rounded = round(float(bd) * 2) / 2
                        bm = "inner (slides over)" if ev["bottom_measurement"] == "inner" else "outer (slides in)"
                        k = f"bottom:{rounded:.1f}:{ev['bottom_measurement']}"
                        add_to_bucket(
                            k,
                            f"Ø {rounded:.1f} mm {bm}",
                            ev,
                            subtitle="Bottom end",
                            filter_param=("q", f"Ø{rounded:.1f}"),
                        )
                    if ev["top_style"] == "tube" and ev["top_diameter"] is not None:
                        td = round(float(ev["top_diameter"]) * 2) / 2
                        tm = "inner (slides over)" if ev["top_measurement"] == "inner" else "outer (slides in)"
                        k2 = f"top:{td:.1f}:{ev['top_measurement']}"
                        add_to_bucket(
                            k2,
                            f"Ø {td:.1f} mm {tm}",
                            ev,
                            subtitle="Top tube end",
                            filter_param=("q", f"Ø{td:.1f}"),
                        )
                    elif ev["top_style"] in ("cleantec", "dyson"):
                        lbl = "Festool CLEANTEC D27" if ev["top_style"] == "cleantec" else "Dyson V6"
                        add_to_bucket(
                            f"top:{ev['top_style']}",
                            lbl,
                            ev,
                            subtitle="Named top connector",
                            filter_param=("top_style", ev["top_style"]),
                        )
                elif group_by == "preset":
                    pid = ev["preset_id"] or "__custom__"
                    lbl = ev["preset_id"] or "Custom from scratch"
                    if ev["preset_id"] and ev["customized"]:
                        k = f"{pid}:custom"
                        lbl = f"{ev['preset_id']} (customized)"
                    else:
                        k = pid
                    add_to_bucket(
                        k,
                        lbl,
                        ev,
                        subtitle=ev["top_style"],
                        filter_param=("preset_id", pid),
                    )
                elif group_by == "visitor":
                    v_key = ev["known_email"] or ev["ip_address"]
                    if ev["known_name"] and ev["known_email"]:
                        lbl = f"{ev['known_name']} ({ev['known_email']})"
                        sub = f"IP {ev['ip_address']} · {ev['device_type']}"
                    else:
                        lbl = ev["ip_address"]
                        sub = f"{ev['device_type']} · {ev['language'].upper()}"
                    add_to_bucket(
                        v_key,
                        lbl,
                        ev,
                        subtitle=sub,
                        filter_param=("q", ev["known_email"] or ev["ip_address"]),
                    )
                elif group_by == "day":
                    day = ev["created_at"][:10]
                    add_to_bucket(day, day, ev, subtitle="UTC date")

            for b in buckets.values():
                b["unique_visitors"] = len(b["ips"])
                del b["ips"]
                top_sorted = sorted(b["top_specs"].items(), key=lambda x: -x[1])[:3]
                b["top_specs_list"] = [s for s, _ in top_sorted]
                del b["top_specs"]
                groups.append(b)

            if group_by == "day":
                groups.sort(key=lambda x: x["key"], reverse=True)
            else:
                groups.sort(
                    key=lambda x: (
                        x["order_paid"],
                        x["order_created"] + x["stl_download"] + x["cart_add"],
                        x["unique_visitors"],
                        x["total"],
                        x["last_seen"],
                    ),
                    reverse=True,
                )

        return {
            "kpis": kpis,
            "groups": groups[:100],
            "events": all_events[:limit],
            "total_matching_events": len(all_events),
            "presets_seen": [r[0] for r in presets_rows],
        }

    def get_active_ip_block(self, ip_address: str) -> dict[str, Any] | None:
        """Return active IP lockout record if this IP is currently blocked, else None."""
        now = _now_iso()
        with self._tx() as conn:
            row = conn.execute(
                "SELECT * FROM admin_ip_blocks WHERE ip_address = ?", (ip_address,)
            ).fetchone()
            if row is None:
                return None
            if row["blocked_until"] <= now:
                conn.execute("DELETE FROM admin_ip_blocks WHERE ip_address = ?", (ip_address,))
                return None
            return dict(row)

    def record_admin_login_attempt(
        self,
        *,
        ip_address: str,
        username: str | None,
        outcome: str,
        path: str,
        user_agent: str | None = None,
        device_type: str = "desktop",
        max_allowed_failures: int = 3,
        lockout_hours: int = 5,
    ) -> dict[str, Any] | None:
        """Log an admin auth attempt and enforce 5-hour IP lockout after > max_allowed_failures.

        Returns the active lockout dict if this attempt triggered a lockout, else None.
        Never stores passwords.
        """
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat(timespec="seconds")
        clean_ip = (ip_address or "unknown").strip()[:64]
        clean_user = (username or "").strip()[:120] or None
        clean_path = (path or "/admin").strip()[:200]
        clean_ua = (user_agent or "").strip()[:300] or None
        clean_dev = device_type if device_type in ("mobile", "desktop", "bot") else "desktop"

        with self._tx() as conn:
            if outcome == "success":
                # Deduplicate repeated Basic-Auth requests from the same IP+user within 30 minutes
                cutoff = (now_dt - timedelta(minutes=30)).isoformat(timespec="seconds")
                recent = conn.execute(
                    "SELECT id FROM admin_login_attempts "
                    "WHERE ip_address = ? AND COALESCE(username, '') = ? AND outcome = 'success' "
                    "AND created_at >= ? LIMIT 1",
                    (clean_ip, clean_user or "", cutoff),
                ).fetchone()
                conn.execute("DELETE FROM admin_ip_blocks WHERE ip_address = ?", (clean_ip,))
                if recent is None:
                    conn.execute(
                        "INSERT INTO admin_login_attempts "
                        "(created_at, ip_address, username, outcome, path, user_agent, device_type, locked_until) "
                        "VALUES (?, ?, ?, 'success', ?, ?, ?, NULL)",
                        (now, clean_ip, clean_user, clean_path, clean_ua, clean_dev),
                    )
                return None

            if outcome == "blocked":
                # Avoid DB bloat if a bot hammers while already locked: log at most 1 blocked row / 5 min
                cutoff = (now_dt - timedelta(minutes=5)).isoformat(timespec="seconds")
                recent = conn.execute(
                    "SELECT id FROM admin_login_attempts "
                    "WHERE ip_address = ? AND outcome = 'blocked' AND created_at >= ? LIMIT 1",
                    (clean_ip, cutoff),
                ).fetchone()
                block = conn.execute(
                    "SELECT * FROM admin_ip_blocks WHERE ip_address = ?", (clean_ip,)
                ).fetchone()
                locked_until = block["blocked_until"] if block else None
                if recent is None:
                    conn.execute(
                        "INSERT INTO admin_login_attempts "
                        "(created_at, ip_address, username, outcome, path, user_agent, device_type, locked_until) "
                        "VALUES (?, ?, ?, 'blocked', ?, ?, ?, ?)",
                        (now, clean_ip, clean_user, clean_path, clean_ua, clean_dev, locked_until),
                    )
                return dict(block) if block else None

            # outcome == "failed"
            # Count consecutive failures for this IP within the lockout window since last success
            window_cutoff = (now_dt - timedelta(hours=lockout_hours)).isoformat(timespec="seconds")
            last_ok = conn.execute(
                "SELECT MAX(created_at) FROM admin_login_attempts "
                "WHERE ip_address = ? AND outcome = 'success'",
                (clean_ip,),
            ).fetchone()[0]
            since = max(window_cutoff, last_ok) if last_ok else window_cutoff
            prior_fails = conn.execute(
                "SELECT COUNT(*) FROM admin_login_attempts "
                "WHERE ip_address = ? AND outcome = 'failed' AND created_at >= ?",
                (clean_ip, since),
            ).fetchone()[0]
            total_fails = int(prior_fails) + 1

            block_record: dict[str, Any] | None = None
            locked_until: str | None = None
            if total_fails > max_allowed_failures:
                locked_until = (now_dt + timedelta(hours=lockout_hours)).isoformat(timespec="seconds")
                conn.execute(
                    """
                    INSERT INTO admin_ip_blocks (ip_address, failed_count, blocked_at, blocked_until, last_username)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(ip_address) DO UPDATE SET
                        failed_count = excluded.failed_count,
                        blocked_at = excluded.blocked_at,
                        blocked_until = excluded.blocked_until,
                        last_username = excluded.last_username
                    """,
                    (clean_ip, total_fails, now, locked_until, clean_user),
                )
                block_record = {
                    "ip_address": clean_ip,
                    "failed_count": total_fails,
                    "blocked_at": now,
                    "blocked_until": locked_until,
                    "last_username": clean_user,
                }

            conn.execute(
                "INSERT INTO admin_login_attempts "
                "(created_at, ip_address, username, outcome, path, user_agent, device_type, locked_until) "
                "VALUES (?, ?, ?, 'failed', ?, ?, ?, ?)",
                (now, clean_ip, clean_user, clean_path, clean_ua, clean_dev, locked_until),
            )
            return block_record

    def unblock_ip(self, ip_address: str) -> bool:
        with self._tx() as conn:
            cur = conn.execute("DELETE FROM admin_ip_blocks WHERE ip_address = ?", (ip_address.strip(),))
            return cur.rowcount > 0

    def query_login_history(
        self,
        *,
        days: int = 30,
        outcome: str = "all",
        search_query: str = "",
        limit: int = 200,
    ) -> dict[str, Any]:
        now = _now_iso()
        clauses: list[str] = []
        params: list[Any] = []
        if days > 0:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
            clauses.append("created_at >= ?")
            params.append(cutoff)
        if outcome in ("success", "failed", "blocked"):
            clauses.append("outcome = ?")
            params.append(outcome)
        q = (search_query or "").strip()
        if q:
            like = f"%{q}%"
            clauses.append("(ip_address LIKE ? OR COALESCE(username, '') LIKE ? OR path LIKE ?)")
            params.extend([like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self._tx() as conn:
            # Prune expired blocks first
            conn.execute("DELETE FROM admin_ip_blocks WHERE blocked_until <= ?", (now,))
            active_blocks = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM admin_ip_blocks ORDER BY blocked_until DESC"
                ).fetchall()
            ]
            rows = conn.execute(
                f"SELECT * FROM admin_login_attempts {where} ORDER BY created_at DESC, id DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
            counts_rows = conn.execute(
                f"SELECT outcome, COUNT(*) AS cnt FROM admin_login_attempts {where} GROUP BY outcome",
                params,
            ).fetchall()
            unique_ips = conn.execute(
                f"SELECT COUNT(DISTINCT ip_address) FROM admin_login_attempts {where}",
                params,
            ).fetchone()[0]

        counts = {"success": 0, "failed": 0, "blocked": 0}
        for cr in counts_rows:
            if cr["outcome"] in counts:
                counts[cr["outcome"]] = int(cr["cnt"])

        return {
            "active_blocks": active_blocks,
            "attempts": [dict(r) for r in rows],
            "kpis": {
                "active_blocks": len(active_blocks),
                "failed": counts["failed"],
                "blocked": counts["blocked"],
                "success": counts["success"],
                "unique_ips": int(unique_ips or 0),
            },
        }

    def count_recent_contact_submissions(self, ip_address: str, *, hours: int = 1) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
        with self._tx() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM contact_messages WHERE ip_address = ? AND created_at >= ?",
                (ip_address, cutoff),
            ).fetchone()
            return int(row[0] if row else 0)

    def has_duplicate_contact_message(self, ip_address: str, email: str, message: str) -> bool:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
        norm_msg = message.strip().lower()
        with self._tx() as conn:
            rows = conn.execute(
                "SELECT message FROM contact_messages "
                "WHERE (ip_address = ? OR LOWER(email) = LOWER(?)) AND created_at >= ? AND is_spam = 0",
                (ip_address, email.strip(), cutoff),
            ).fetchall()
            return any((r["message"] or "").strip().lower() == norm_msg for r in rows)

    def create_contact_message(
        self,
        *,
        ip_address: str,
        language: str,
        topic: str,
        name: str,
        email: str,
        country: str = "",
        model_or_order: str = "",
        message: str,
        is_spam: bool = False,
        spam_reason: str | None = None,
    ) -> dict[str, Any]:
        now = _now_iso()
        with self._tx() as conn:
            cur = conn.execute(
                """
                INSERT INTO contact_messages (
                    created_at, ip_address, language, topic, name, email,
                    country, model_or_order, message, status, is_spam, spam_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    (ip_address or "unknown").strip()[:64],
                    "en" if language == "en" else "nl",
                    topic.strip()[:64],
                    name.strip()[:120],
                    email.strip()[:160],
                    country.strip()[:80] or None,
                    model_or_order.strip()[:160] or None,
                    message.strip()[:3000],
                    "spam" if is_spam else "new",
                    int(bool(is_spam)),
                    (spam_reason or "").strip()[:80] or None,
                ),
            )
            row = conn.execute("SELECT * FROM contact_messages WHERE id = ?", (cur.lastrowid,)).fetchone()
            d = dict(row)
            d["is_spam"] = bool(d["is_spam"])
            return d

    def list_contact_messages(self, status_filter: str = "active", limit: int = 150) -> dict[str, Any]:
        with self._tx() as conn:
            if status_filter == "spam":
                rows = conn.execute(
                    "SELECT * FROM contact_messages WHERE is_spam = 1 ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            elif status_filter in ("new", "replied", "archived"):
                rows = conn.execute(
                    "SELECT * FROM contact_messages WHERE is_spam = 0 AND status = ? ORDER BY created_at DESC LIMIT ?",
                    (status_filter, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM contact_messages WHERE is_spam = 0 ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            counts = {
                "new": conn.execute("SELECT COUNT(*) FROM contact_messages WHERE is_spam = 0 AND status = 'new'").fetchone()[0],
                "replied": conn.execute("SELECT COUNT(*) FROM contact_messages WHERE is_spam = 0 AND status = 'replied'").fetchone()[0],
                "total_legit": conn.execute("SELECT COUNT(*) FROM contact_messages WHERE is_spam = 0").fetchone()[0],
                "spam": conn.execute("SELECT COUNT(*) FROM contact_messages WHERE is_spam = 1").fetchone()[0],
            }
        items = []
        for r in rows:
            d = dict(r)
            d["is_spam"] = bool(d["is_spam"])
            items.append(d)
        return {"messages": items, "counts": counts}

    def update_contact_status(self, message_id: int, new_status: str) -> bool:
        if new_status not in ("new", "replied", "archived"):
            raise ValueError(f"Unsupported contact message status: {new_status}")
        with self._tx() as conn:
            cur = conn.execute(
                "UPDATE contact_messages SET status = ? WHERE id = ?",
                (new_status, int(message_id)),
            )
            return cur.rowcount > 0

    def list_tool_models(
        self,
        *,
        active_only: bool = False,
        brand: str = "",
        search_query: str = "",
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if active_only:
            clauses.append("active = 1")
        if brand.strip():
            clauses.append("LOWER(brand) = LOWER(?)")
            params.append(brand.strip())
        if search_query.strip():
            like = f"%{search_query.strip()}%"
            clauses.append(
                "(brand LIKE ? OR model_number LIKE ? OR description_nl LIKE ? OR description_en LIKE ? OR notes LIKE ?)"
            )
            params.extend([like] * 5)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._tx() as conn:
            rows = conn.execute(
                f"SELECT * FROM tool_models {where} ORDER BY LOWER(brand) ASC, LOWER(model_number) ASC",
                params,
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["active"] = bool(d["active"])
            d["diameter_mm"] = round(float(d["diameter_mm"]), 1)
            d["length_mm"] = int(d["length_mm"])
            out.append(d)
        return out

    def list_tool_brands(self, *, active_only: bool = False) -> list[str]:
        where = "WHERE active = 1" if active_only else ""
        with self._tx() as conn:
            rows = conn.execute(
                f"SELECT DISTINCT brand FROM tool_models {where} ORDER BY LOWER(brand) ASC"
            ).fetchall()
        return [str(r[0]) for r in rows]

    def create_tool_model(
        self,
        *,
        brand: str,
        model_number: str,
        diameter_mm: float,
        measurement: str,
        length_mm: int = 28,
        description_nl: str = "",
        description_en: str = "",
        notes: str = "",
        active: bool = True,
    ) -> dict[str, Any]:
        b = brand.strip()[:80]
        m = model_number.strip()[:80]
        if not b or not m:
            raise ValueError("Brand and model number are required.")
        if measurement not in ("inner", "outer"):
            raise ValueError("Measurement must be 'inner' (slides over) or 'outer' (slides in).")
        diam = round(float(diameter_mm), 1)
        if not (10.0 <= diam <= 120.0):
            raise ValueError("Diameter must be between 10.0 and 120.0 mm.")
        length = int(length_mm)
        if not (15 <= length <= 60):
            raise ValueError("Length must be between 15 and 60 mm.")
        now = _now_iso()
        with self._tx() as conn:
            cur = conn.execute(
                """
                INSERT INTO tool_models (
                    brand, model_number, description_nl, description_en,
                    diameter_mm, measurement, length_mm, notes, active,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    b,
                    m,
                    description_nl.strip()[:140],
                    description_en.strip()[:140],
                    diam,
                    measurement,
                    length,
                    notes.strip()[:300],
                    int(bool(active)),
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM tool_models WHERE id = ?", (cur.lastrowid,)).fetchone()
        d = dict(row)
        d["active"] = bool(d["active"])
        return d

    def update_tool_model(
        self,
        model_id: int,
        *,
        brand: str,
        model_number: str,
        diameter_mm: float,
        measurement: str,
        length_mm: int = 28,
        description_nl: str = "",
        description_en: str = "",
        notes: str = "",
        active: bool = True,
    ) -> dict[str, Any] | None:
        b = brand.strip()[:80]
        m = model_number.strip()[:80]
        if not b or not m:
            raise ValueError("Brand and model number are required.")
        if measurement not in ("inner", "outer"):
            raise ValueError("Measurement must be 'inner' (slides over) or 'outer' (slides in).")
        diam = round(float(diameter_mm), 1)
        if not (10.0 <= diam <= 120.0):
            raise ValueError("Diameter must be between 10.0 and 120.0 mm.")
        length = int(length_mm)
        if not (15 <= length <= 60):
            raise ValueError("Length must be between 15 and 60 mm.")
        now = _now_iso()
        with self._tx() as conn:
            cur = conn.execute(
                """
                UPDATE tool_models
                SET brand = ?, model_number = ?, description_nl = ?, description_en = ?,
                    diameter_mm = ?, measurement = ?, length_mm = ?, notes = ?,
                    active = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    b,
                    m,
                    description_nl.strip()[:140],
                    description_en.strip()[:140],
                    diam,
                    measurement,
                    length,
                    notes.strip()[:300],
                    int(bool(active)),
                    now,
                    int(model_id),
                ),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM tool_models WHERE id = ?", (int(model_id),)).fetchone()
        d = dict(row)
        d["active"] = bool(d["active"])
        return d

    def delete_tool_model(self, model_id: int) -> bool:
        with self._tx() as conn:
            cur = conn.execute("DELETE FROM tool_models WHERE id = ?", (int(model_id),))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Discount codes. Uses are counted from orders, so nothing can drift out of step.
    # ------------------------------------------------------------------
    def _discount_rows(self, conn: sqlite3.Connection, code: str | None = None) -> list[dict[str, Any]]:
        held_since = (datetime.now(timezone.utc) - timedelta(minutes=DISCOUNT_HOLD_MINUTES)).isoformat(
            timespec="seconds"
        )
        rows = conn.execute(
            f"""
            SELECT d.*,
                (SELECT COUNT(*) FROM orders o WHERE o.discount_code = d.code
                    AND o.status IN ('paid', 'printing', 'posted', 'reprint')) AS used_count,
                (SELECT COUNT(*) FROM orders o WHERE o.discount_code = d.code
                    AND o.status = 'pending_payment' AND o.created_at >= ?) AS held_count,
                (SELECT COUNT(*) FROM orders o WHERE o.discount_code = d.code) AS order_count
            FROM discount_codes d
            {"WHERE d.code = ?" if code is not None else ""}
            ORDER BY d.active DESC, d.created_at DESC, d.code
            """,
            (held_since, code) if code is not None else (held_since,),
        ).fetchall()
        return [{**dict(r), "active": bool(r["active"])} for r in rows]

    def _discount_row(self, conn: sqlite3.Connection, code: str) -> dict[str, Any] | None:
        rows = self._discount_rows(conn, code)
        return rows[0] if rows else None

    def get_discount_code(self, code: str) -> dict[str, Any] | None:
        with self._tx() as conn:
            return self._discount_row(conn, normalize_discount_code(code))

    def list_discount_codes(self) -> list[dict[str, Any]]:
        with self._tx() as conn:
            return self._discount_rows(conn)

    @staticmethod
    def _validate_discount(
        kind: str, value: int, min_subtotal_cents: int, max_uses: int | None, expires_on: str | None
    ) -> tuple[int, str | None]:
        if kind not in DISCOUNT_KINDS:
            raise ValueError("Choose a discount type.")
        if kind == "shipping":
            value = 0
        elif kind == "percent" and not 1 <= value <= 100:
            raise ValueError("A percentage must be between 1 and 100.")
        elif kind == "amount" and not 1 <= value <= 50000:
            raise ValueError("An amount must be between €0.01 and €500.")
        if not 0 <= min_subtotal_cents <= 1000000:
            raise ValueError("The minimum order must be between €0 and €10,000.")
        if max_uses is not None and max_uses < 1:
            raise ValueError("The maximum number of uses must be at least 1, or empty for no limit.")
        if expires_on:
            try:
                expires_on = date.fromisoformat(expires_on).isoformat()
            except ValueError as exc:
                raise ValueError("The last day must be a valid date.") from exc
        return value, expires_on or None

    def create_discount_code(
        self,
        *,
        code: str,
        kind: str,
        value: int = 0,
        min_subtotal_cents: int = 0,
        max_uses: int | None = None,
        expires_on: str | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        """Create a code; an empty code gets a random one that is hard to guess."""
        value, expires_on = self._validate_discount(kind, value, min_subtotal_cents, max_uses, expires_on)
        code = normalize_discount_code(code)
        if not code:
            chars = "".join(secrets.choice(DISCOUNT_CODE_ALPHABET) for _ in range(8))
            code = f"{chars[:4]}-{chars[4:]}"
        if not re.fullmatch(r"[A-Z0-9_-]{3,32}", code):
            raise ValueError("Use 3 to 32 letters, digits, - or _ in a code.")
        now = _now_iso()
        with self._tx() as conn:
            if conn.execute("SELECT 1 FROM discount_codes WHERE code = ?", (code,)).fetchone():
                raise ValueError(f"{code} already exists.")
            conn.execute(
                """
                INSERT INTO discount_codes (
                    code, kind, value, min_subtotal_cents, max_uses, expires_on, note,
                    active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (code, kind, value, min_subtotal_cents, max_uses, expires_on, note.strip()[:200], now, now),
            )
            return self._discount_row(conn, code)  # type: ignore[return-value]

    def update_discount_code(
        self,
        code: str,
        *,
        kind: str,
        value: int,
        min_subtotal_cents: int,
        max_uses: int | None,
        expires_on: str | None,
        note: str,
        active: bool,
    ) -> dict[str, Any] | None:
        value, expires_on = self._validate_discount(kind, value, min_subtotal_cents, max_uses, expires_on)
        with self._tx() as conn:
            conn.execute(
                """
                UPDATE discount_codes
                SET kind = ?, value = ?, min_subtotal_cents = ?, max_uses = ?, expires_on = ?,
                    note = ?, active = ?, updated_at = ?
                WHERE code = ?
                """,
                (kind, value, min_subtotal_cents, max_uses, expires_on, note.strip()[:200], int(active), _now_iso(), code),
            )
            return self._discount_row(conn, code)

    def delete_discount_code(self, code: str) -> bool:
        """Delete a code no order has used; a used code can only be switched off."""
        with self._tx() as conn:
            cur = conn.execute(
                "DELETE FROM discount_codes WHERE code = ? "
                "AND NOT EXISTS (SELECT 1 FROM orders WHERE discount_code = ?)",
                (code, code),
            )
            return cur.rowcount == 1

    def ping(self) -> bool:
        with self._tx() as conn:
            conn.execute("SELECT 1").fetchone()
            return True
