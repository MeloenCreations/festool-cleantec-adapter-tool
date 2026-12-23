"""SQLite (WAL mode) immutable Orders store and restart-safe render job queue."""

from __future__ import annotations

import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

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
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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
        order_type: str = "initial",
        parent_order_id: str | None = None,
        initial_status: str = "pending_payment",
        initial_render_status: str = "none",
        items: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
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
            order_id = self._next_order_id(conn, parent_order_id)
            conn.execute(
                """
                INSERT INTO orders (
                    order_id, public_token, parent_order_id, order_type, status,
                    render_status, preset_id, customized, config_json, config_url, items_json,
                    material, quantity, unit_price_cents, subtotal_cents, shipping_cents,
                    total_cents, vat_cents, language, customer_name, customer_email,
                    street, house_number, postal_code, city, paid_at, created_at, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    'PETG', ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    order_id, token, parent_order_id, order_type, initial_status,
                    initial_render_status, preset_id, int(customized),
                    json.dumps(config_dict, sort_keys=True), config_url, serialized_items,
                    quantity, unit_price_cents, subtotal_cents, shipping_cents,
                    total_cents, vat_cents, language, customer_name, customer_email,
                    street, house_number, postal_code, city, paid_at, now, now,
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

    def list_orders(self, status_filter: str | None = None) -> list[dict[str, Any]]:
        with self._tx() as conn:
            if status_filter == "render_failed":
                rows = conn.execute(
                    "SELECT * FROM orders WHERE render_status = 'failed' ORDER BY created_at DESC"
                ).fetchall()
            elif status_filter == "reprint":
                rows = conn.execute(
                    "SELECT * FROM orders WHERE order_type != 'initial' OR status = 'reprint' ORDER BY created_at DESC"
                ).fetchall()
            elif status_filter and status_filter != "all":
                rows = conn.execute(
                    "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC",
                    (status_filter,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
            return [self._row_to_dict(r) for r in rows]  # type: ignore[misc]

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

    def ping(self) -> bool:
        with self._tx() as conn:
            conn.execute("SELECT 1").fetchone()
            return True
