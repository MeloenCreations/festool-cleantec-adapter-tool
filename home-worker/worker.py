#!/usr/bin/env python3
"""Home companion worker for vacuumadapter.com:

1. Polls https://vacuumadapter.com/api/worker/orders and sends an instant SMS
   via the local MQTT SMS bridge (sms-mqtt-bridge) when a new paid order arrives.
2. Polls https://vacuumadapter.com/api/worker/render-jobs/next and renders heavy
   or failed STL jobs locally with openscad-nightly (--backend=manifold), then
   uploads the verified binary STL back to vacuumadapter.com.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import signal
import sqlite3
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx
import paho.mqtt.client as mqtt

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("vacuum-home-worker")


@dataclass(frozen=True)
class WorkerConfig:
    shop_base_url: str
    worker_api_token: str
    mqtt_host: str
    mqtt_port: int
    mqtt_topic_prefix: str
    mqtt_username: str
    mqtt_password: str
    mqtt_tls: bool
    sms_recipients: tuple[str, ...]
    poll_interval_seconds: int
    stale_queued_seconds: int
    render_timeout_seconds: int
    seed_existing_on_first_boot: bool
    openscad_binary: str
    data_dir: Path

    @classmethod
    def from_env(cls) -> "WorkerConfig":
        port = int(os.environ.get("MQTT_PORT", "1883").strip() or "1883")
        tls_raw = os.environ.get("MQTT_TLS", "false").strip().lower()
        return cls(
            shop_base_url=os.environ.get("SHOP_BASE_URL", "https://vacuumadapter.com").strip().rstrip("/"),
            worker_api_token=os.environ.get("WORKER_API_TOKEN", "").strip(),
            mqtt_host=os.environ.get("MQTT_HOST", "192.168.1.155").strip(),
            mqtt_port=port,
            mqtt_topic_prefix=os.environ.get("MQTT_TOPIC_PREFIX", "sms").strip().strip("/") or "sms",
            mqtt_username=os.environ.get("MQTT_USERNAME", "").strip(),
            mqtt_password=os.environ.get("MQTT_PASSWORD", ""),
            mqtt_tls=tls_raw in ("1", "true", "yes", "on") or port == 8883,
            sms_recipients=parse_recipients(os.environ.get("SMS_TO", "")),
            poll_interval_seconds=max(3, int(os.environ.get("POLL_INTERVAL_SECONDS", "10"))),
            stale_queued_seconds=max(5, int(os.environ.get("STALE_QUEUED_SECONDS", "45"))),
            render_timeout_seconds=max(30, int(os.environ.get("RENDER_TIMEOUT_SECONDS", "300"))),
            seed_existing_on_first_boot=os.environ.get("SEED_EXISTING_ON_FIRST_BOOT", "true").strip().lower()
            not in ("0", "false", "no", "off"),
            openscad_binary=os.environ.get("OPENSCAD_BINARY", "openscad-nightly").strip(),
            data_dir=Path(os.environ.get("DATA_DIR", "/data")),
        )


@dataclass(frozen=True)
class SmsResult:
    ok: bool
    message_id: str | None = None
    error: str | None = None


class StateStore:
    """SQLite persistence preventing duplicate SMS alerts across restarts."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notified_orders (
                    order_id TEXT PRIMARY KEY,
                    notified_at TEXT NOT NULL,
                    mqtt_msg_id TEXT
                );
                CREATE TABLE IF NOT EXISTS rendered_orders (
                    order_id TEXT PRIMARY KEY,
                    rendered_at TEXT NOT NULL,
                    triangles INTEGER NOT NULL,
                    duration_ms INTEGER NOT NULL
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=10.0)

    def is_initialized(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = 'initialized'").fetchone()
            return row is not None

    def mark_initialized(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('initialized', ?)",
                (now,),
            )

    def is_notified(self, order_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM notified_orders WHERE order_id = ?", (order_id,)
            ).fetchone()
            return row is not None

    def mark_notified(self, order_id: str, mqtt_msg_id: str | None = None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO notified_orders (order_id, notified_at, mqtt_msg_id) VALUES (?, ?, ?)",
                (order_id, now, mqtt_msg_id),
            )

    def record_render(self, order_id: str, triangles: int, duration_ms: int) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO rendered_orders (order_id, rendered_at, triangles, duration_ms) VALUES (?, ?, ?, ?)",
                (order_id, now, triangles, duration_ms),
            )


def parse_recipients(raw: str) -> tuple[str, ...]:
    """Parse comma/semicolon-separated phone numbers and normalize whitespace."""
    out: list[str] = []
    for part in re.split(r"[,;\n]+", raw or ""):
        cleaned = re.sub(r"[\s-]+", "", part.strip())
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return tuple(out)


def format_eur_nl(cents: int) -> str:
    return "EUR " + f"{cents / 100:.2f}".replace(".", ",")


def format_order_sms(order: dict[str, Any], shop_base_url: str) -> str:
    """Build a concise GSM-friendly Dutch SMS for a newly paid order."""
    oid = order["order_id"]
    total = format_eur_nl(int(order.get("total_cents", 0)))
    name = (order.get("customer_name") or "Klant").strip()
    city = (order.get("city") or "").strip()
    qty = int(order.get("quantity") or 1)
    who = f"{name} ({city})" if city else name
    reprint_tag = " [HERDRUK]" if order.get("order_type") and order.get("order_type") != "initial" else ""
    line_items = order.get("items") or []
    if len(line_items) > 1:
        lines = [
            f"Nieuwe bestelling {oid}{reprint_tag} ({total})",
            f"{who} - {qty}x PETG ({len(line_items)} ontwerpen):",
        ]
        for li in line_items[:4]:
            idx = li.get("item_index", "?")
            li_qty = int(li.get("quantity") or 1)
            li_top = (li.get("top_summary") or "").split("(")[0].strip()
            li_bot = (li.get("bottom_summary") or "").split("(")[0].strip()
            lines.append(f"{idx}) {li_qty}x {li_top} -> {li_bot}")
        if len(line_items) > 4:
            lines.append(f"+ {len(line_items) - 4} extra ontwerp(en)")
        lines.append(f"Admin: {shop_base_url}/admin")
        return "\n".join(lines)

    top = (order.get("top_summary") or "").strip()
    bot = (order.get("bottom_summary") or "").strip()
    return (
        f"Nieuwe bestelling {oid}{reprint_tag} ({total})\n"
        f"{who} - {qty}x PETG\n"
        f"Boven: {top}\n"
        f"Onder: {bot}\n"
        f"Admin: {shop_base_url}/admin"
    )


def send_mqtt_sms(
    cfg: WorkerConfig,
    text: str,
    *,
    to_number: str | None = None,
    timeout: float = 45.0,
) -> SmsResult:
    """Publish SMS request to sms-mqtt-bridge and wait for delivery confirmation.

    Matches the exact protocol implemented in chat-gateway/app/sms.py.
    """
    dest = (to_number or (cfg.sms_recipients[0] if cfg.sms_recipients else "")).strip()
    if not dest:
        return SmsResult(ok=False, error="SMS destination number is empty")
    if not cfg.mqtt_host:
        return SmsResult(ok=False, error="MQTT_HOST is empty")

    corr_id = str(uuid.uuid4())
    send_topic = f"{cfg.mqtt_topic_prefix}/send"
    sent_topic = f"{cfg.mqtt_topic_prefix}/sent"
    status_topic = f"{cfg.mqtt_topic_prefix}/status"

    connected_ev = threading.Event()
    subscribed_ev = threading.Event()
    done_ev = threading.Event()
    connect_err: list[str] = []
    bridge_status: list[str] = []
    result_holder: list[SmsResult] = []

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"vacuum-worker-{corr_id[:8]}",
        protocol=mqtt.MQTTv311,
    )
    if cfg.mqtt_username:
        client.username_pw_set(cfg.mqtt_username, cfg.mqtt_password)
    if cfg.mqtt_tls:
        client.tls_set(cert_reqs=ssl.CERT_REQUIRED)

    def on_connect(c: mqtt.Client, _u: Any, _f: Any, reason_code: Any, _p: Any = None) -> None:
        if getattr(reason_code, "is_failure", False):
            connect_err.append(str(reason_code))
            connected_ev.set()
            return
        c.subscribe([(sent_topic, 1), (status_topic, 0)])
        connected_ev.set()

    def on_subscribe(_c: mqtt.Client, _u: Any, _mid: Any, _rc: Any, _p: Any = None) -> None:
        subscribed_ev.set()

    def on_message(_c: mqtt.Client, _u: Any, msg: mqtt.MQTTMessage) -> None:
        raw = msg.payload.decode("utf-8", errors="replace").strip()
        if msg.topic == status_topic:
            bridge_status.append(raw.lower())
            return
        if msg.topic != sent_topic:
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return
        if not isinstance(data, dict) or data.get("id") != corr_id:
            return
        if data.get("status") == "sent":
            refs = data.get("references")
            msg_id = f"mqtt:{corr_id[:8]}" + (f":ref={refs}" if refs else "")
            result_holder.append(SmsResult(ok=True, message_id=msg_id))
        else:
            err = data.get("error") or data.get("status") or "sms-mqtt-bridge error"
            result_holder.append(SmsResult(ok=False, error=str(err)))
        done_ev.set()

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message

    try:
        client.connect(cfg.mqtt_host, cfg.mqtt_port, keepalive=30)
        client.loop_start()
        if not connected_ev.wait(timeout=min(10.0, timeout)):
            return SmsResult(ok=False, error=f"Timed out connecting to MQTT broker {cfg.mqtt_host}:{cfg.mqtt_port}")
        if connect_err:
            return SmsResult(ok=False, error=f"MQTT connection failed: {connect_err[0]}")
        subscribed_ev.wait(timeout=5.0)

        payload = json.dumps({"id": corr_id, "to": dest, "text": text}, ensure_ascii=False)
        info = client.publish(send_topic, payload=payload, qos=1)
        info.wait_for_publish(timeout=min(10.0, timeout))
        if not info.is_published():
            return SmsResult(ok=False, error=f"Failed to publish SMS request to {send_topic}")

        if done_ev.wait(timeout=timeout) and result_holder:
            return result_holder[0]

        suffix = " (sms-mqtt-bridge is offline)" if bridge_status and bridge_status[-1] == "offline" else ""
        return SmsResult(
            ok=False,
            error=f"Timed out waiting for sms-mqtt-bridge confirmation on {sent_topic}{suffix}",
        )
    finally:
        try:
            client.loop_stop()
        except Exception:
            pass
        try:
            client.disconnect()
        except Exception:
            pass


def verify_binary_stl(data: bytes) -> int:
    if len(data) < 84:
        raise RuntimeError("Rendered STL is truncated (fewer than 84 bytes).")
    count = struct.unpack_from("<I", data, 80)[0]
    if count == 0 or len(data) != 84 + count * 50:
        raise RuntimeError(f"Invalid binary STL: {len(data)} bytes for {count} triangles.")
    return count


def render_scad_locally(scad_text: str, binary: str, timeout: int) -> tuple[bytes, int]:
    """Render an OpenSCAD model locally with Manifold backend and verify manifold output."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        scad_path = folder / "adapter.scad"
        stl_path = folder / "adapter.stl"
        scad_path.write_text(scad_text, encoding="utf-8")
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        cmd = [binary, "--export-format=binstl", "--backend=manifold", "-o", str(stl_path), str(scad_path)]
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                proc.kill()
            proc.communicate()
            raise RuntimeError(f"Local OpenSCAD timed out after {timeout}s.") from exc
        output = (stderr or "") + (stdout or "")
        if proc.returncode != 0 or not stl_path.exists():
            raise RuntimeError(output.strip() or f"OpenSCAD exited with {proc.returncode}")
        if re.search(r"Status:\s+(?!NoError\b)\S+", output) or re.search(r"Simple:\s+no\b", output):
            raise RuntimeError(f"OpenSCAD reported non-manifold mesh:\n{output.strip()}")
        raw = stl_path.read_bytes()
        triangles = verify_binary_stl(raw)
        return raw, triangles


class HomeWorker:
    def __init__(
        self,
        cfg: WorkerConfig,
        store: StateStore,
        *,
        http_client: httpx.Client | None = None,
        sms_sender: Callable[[WorkerConfig, str], SmsResult] = send_mqtt_sms,
        local_renderer: Callable[[str, str, int], tuple[bytes, int]] = render_scad_locally,
    ) -> None:
        self.cfg = cfg
        self.store = store
        self.sms_sender = sms_sender
        self.local_renderer = local_renderer
        self._owns_client = http_client is None
        self.http = http_client or httpx.Client(
            base_url=cfg.shop_base_url,
            headers={"Authorization": f"Bearer {cfg.worker_api_token}"},
            timeout=30.0,
        )

    def send_sms_all(self, text: str) -> list[tuple[str, SmsResult]]:
        results: list[tuple[str, SmsResult]] = []
        for number in self.cfg.sms_recipients:
            res = self.sms_sender(self.cfg, text, to_number=number)
            results.append((number, res))
        return results

    def close(self) -> None:
        if self._owns_client:
            self.http.close()

    def write_heartbeat(self) -> None:
        self.cfg.data_dir.mkdir(parents=True, exist_ok=True)
        (self.cfg.data_dir / "heartbeat").write_text(f"{time.time():.3f}", encoding="utf-8")

    def poll_orders_and_notify(self) -> int:
        resp = self.http.get("/api/worker/orders", params={"limit": 50})
        resp.raise_for_status()
        orders = resp.json().get("orders", [])

        if not self.store.is_initialized():
            if self.cfg.seed_existing_on_first_boot:
                for order in orders:
                    self.store.mark_notified(order["order_id"], "seeded-on-first-boot")
                logger.info("First boot: seeded %d existing order(s) without sending duplicate SMS.", len(orders))
            self.store.mark_initialized()
            if self.cfg.seed_existing_on_first_boot:
                return 0

        sent_count = 0
        # Notify oldest-first so multi-order bursts arrive in chronological order
        for order in reversed(orders):
            oid = order["order_id"]
            if self.store.is_notified(oid):
                continue
            sms_text = format_order_sms(order, self.cfg.shop_base_url)
            results = self.send_sms_all(sms_text)
            ok_ids = []
            for number, res in results:
                if res.ok:
                    ok_ids.append(f"{number}:{res.message_id}")
                    logger.info("Sent order SMS for %s to %s (%s)", oid, number, res.message_id)
                else:
                    logger.error("Failed to send order SMS for %s to %s: %s", oid, number, res.error)
            if ok_ids:
                self.store.mark_notified(oid, ",".join(ok_ids))
                sent_count += 1
        return sent_count

    def process_one_remote_render(self, *, force_order_id: str = "") -> str | None:
        params: dict[str, Any] = {"stale_seconds": self.cfg.stale_queued_seconds}
        if force_order_id:
            params["force_order_id"] = force_order_id
        resp = self.http.get("/api/worker/render-jobs/next", params=params)
        resp.raise_for_status()
        job = resp.json().get("job")
        if not job:
            return None

        oid = job["order_id"]
        item_index = int(job.get("item_index", 1))
        stem = str(job.get("artifact_stem") or oid)
        logger.info(
            "Rendering STL locally for %s (item %d, remote status=%s)...",
            stem,
            item_index,
            job.get("render_status"),
        )
        t0 = time.monotonic()
        raw_stl, triangles = self.local_renderer(
            job["scad_text"], self.cfg.openscad_binary, self.cfg.render_timeout_seconds
        )
        duration_ms = int((time.monotonic() - t0) * 1000)

        rendered_dir = self.cfg.data_dir / "rendered"
        rendered_dir.mkdir(parents=True, exist_ok=True)
        (rendered_dir / f"{stem}.stl").write_bytes(raw_stl)

        up = self.http.post(
            f"/api/worker/render-jobs/{oid}/upload",
            params={"item_index": item_index},
            content=raw_stl,
            headers={"Content-Type": "model/stl"},
            timeout=60.0,
        )
        up.raise_for_status()
        self.store.record_render(stem, triangles, duration_ms)
        logger.info(
            "Uploaded locally rendered STL for %s (%d triangles in %d ms)",
            stem,
            triangles,
            duration_ms,
        )
        return stem

    def run_cycle(self) -> None:
        self.write_heartbeat()
        self.poll_orders_and_notify()
        while self.process_one_remote_render() is not None:
            self.write_heartbeat()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VacuumAdapter.com home SMS & STL offload worker")
    parser.add_argument("--once", action="store_true", help="Run a single poll + render cycle and exit.")
    parser.add_argument("--test-sms", help="Send a one-off test SMS via MQTT to all SMS_TO recipients (or --to).")
    parser.add_argument("--to", help="Optional single recipient override for --test-sms.")
    parser.add_argument("--force-render", help="Force local STL render + upload for a specific order ID.")
    args = parser.parse_args(argv)

    cfg = WorkerConfig.from_env()
    if args.test_sms:
        targets = parse_recipients(args.to) if args.to else cfg.sms_recipients
        if not targets:
            print("SMS FAILED: no recipients configured", file=sys.stderr)
            return 1
        all_ok = True
        for number in targets:
            res = send_mqtt_sms(cfg, args.test_sms, to_number=number)
            if res.ok:
                print(f"SMS sent OK ({res.message_id}) to {number}")
            else:
                print(f"SMS FAILED to {number}: {res.error}", file=sys.stderr)
                all_ok = False
        return 0 if all_ok else 1

    if not cfg.worker_api_token:
        logger.error("WORKER_API_TOKEN is required.")
        return 2

    store = StateStore(cfg.data_dir / "worker_state.sqlite3")
    worker = HomeWorker(cfg, store)

    try:
        if args.force_render:
            oid = worker.process_one_remote_render(force_order_id=args.force_render)
            print(f"Force render complete: {oid}")
            return 0 if oid else 1

        if args.once:
            worker.run_cycle()
            return 0

        logger.info(
            "Starting vacuum-home-worker -> %s | MQTT %s:%d (%s) -> %s | poll=%ds",
            cfg.shop_base_url,
            cfg.mqtt_host,
            cfg.mqtt_port,
            cfg.mqtt_topic_prefix,
            ", ".join(cfg.sms_recipients),
            cfg.poll_interval_seconds,
        )
        stop_ev = threading.Event()

        def _handle_signal(_sig: int, _frame: Any) -> None:
            stop_ev.set()

        signal.signal(signal.SIGTERM, _handle_signal)
        signal.signal(signal.SIGINT, _handle_signal)

        while not stop_ev.is_set():
            try:
                worker.run_cycle()
            except Exception:  # noqa: BLE001
                logger.exception("Worker cycle failed; will retry on next interval.")
            stop_ev.wait(timeout=cfg.poll_interval_seconds)
        return 0
    finally:
        worker.close()


if __name__ == "__main__":
    raise SystemExit(main())
