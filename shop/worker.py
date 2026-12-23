"""Restart-safe async Production File render worker and isolated public STL service."""

from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Callable

import generate
from shop import domain
from shop.config import Settings
from shop.db import OrderStore

StlRenderer = Callable[[str, Path], str]


def default_stl_renderer(settings: Settings) -> StlRenderer:
    def _render(scad_text: str, dest: Path) -> str:
        return generate.render_stl(
            scad_text,
            dest,
            timeout=settings.render_timeout_seconds,
            binary=settings.openscad_binary,
            use_lock=False,
        )

    return _render


class RenderWorker:
    """Dedicated priority worker for paid-order Production Files (isolated from public STLs)."""

    def __init__(
        self,
        store: OrderStore,
        settings: Settings,
        stl_renderer: StlRenderer | None = None,
    ) -> None:
        self.store = store
        self.settings = settings
        self.stl_renderer = stl_renderer or default_stl_renderer(settings)
        self._wakeup = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._stopped = False

    def recover_on_startup(self) -> int:
        return self.store.reset_stale_rendering_jobs()

    def notify(self) -> None:
        self._wakeup.set()

    def start(self) -> None:
        self.recover_on_startup()
        self._stopped = False
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="production-render-worker")

    async def stop(self) -> None:
        self._stopped = True
        self._wakeup.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self._task.cancel()

    def order_artifacts_dir(self, order_id: str) -> Path:
        return self.settings.orders_dir / order_id

    async def process_one_job(self) -> bool:
        job = self.store.claim_next_render_job(max_retries=self.settings.render_max_retries)
        if job is None:
            return False
        order_id = job["order_id"]
        try:
            items = domain.order_items(job)
            item_count = len(items)
            out_dir = self.order_artifacts_dir(order_id)
            out_dir.mkdir(parents=True, exist_ok=True)

            for idx, item in enumerate(items, start=1):
                item_idx = int(item.get("item_index", idx))
                stem = domain.artifact_stem(order_id, item_idx, item_count)
                cfg = domain.config_from_dict(item["config"])
                scad_text = domain.render_scad_source(cfg)

                scad_path = out_dir / f"{stem}.scad"
                json_path = out_dir / f"{stem}.json"
                stl_path = out_dir / f"{stem}.stl"

                scad_path.write_text(scad_text, encoding="utf-8")
                json_path.write_text(
                    json.dumps(
                        {
                            "order_id": order_id,
                            "item_index": item_idx,
                            "item_count": item_count,
                            "preset_id": item.get("preset_id"),
                            "customized": item.get("customized", False),
                            "config": item["config"],
                            "config_url": item.get("config_url", ""),
                            "material": item.get("material", "PETG"),
                            "quantity": item.get("quantity", 1),
                            "language": job["language"],
                        },
                        indent=2,
                        sort_keys=True,
                    ),
                    encoding="utf-8",
                )
                await asyncio.to_thread(self.stl_renderer, scad_text, stl_path)
                if not stl_path.exists() or stl_path.stat().st_size < 84:
                    raise RuntimeError(f"Renderer produced an empty or missing STL file for {stem}.")
                fp = domain.scad_cache_key(cfg)[:8]
                watermarked = generate.apply_stl_watermark(
                    stl_path.read_bytes(),
                    source=f"ORD:{stem}",
                    fingerprint=fp,
                )
                stl_path.write_bytes(watermarked)
                self.store.mark_item_render_ready(order_id, item_idx)

            if item_count > 1:
                (out_dir / f"{order_id}.json").write_text(
                    json.dumps(
                        {
                            "order_id": order_id,
                            "item_count": item_count,
                            "total_quantity": job["quantity"],
                            "language": job["language"],
                            "items": items,
                        },
                        indent=2,
                        sort_keys=True,
                    ),
                    encoding="utf-8",
                )
            self.store.mark_render_ready(order_id)
        except Exception as exc:  # noqa: BLE001
            self.store.mark_render_failed(
                order_id, str(exc), max_retries=self.settings.render_max_retries
            )
        return True

    async def _loop(self) -> None:
        while not self._stopped:
            did_work = await self.process_one_job()
            if did_work:
                continue
            self._wakeup.clear()
            try:
                await asyncio.wait_for(self._wakeup.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                pass


class RateLimitExceeded(RuntimeError):
    """Raised when a client exceeds the public free-STL hourly rate limit."""


class PublicStlService:
    """Isolated, rate-limited, content-hash-cached free personal-use STL endpoint service."""

    def __init__(
        self,
        settings: Settings,
        stl_renderer: StlRenderer | None = None,
    ) -> None:
        self.settings = settings
        self.stl_renderer = stl_renderer or default_stl_renderer(settings)
        self._semaphore = asyncio.Semaphore(1)
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self.render_calls = 0

    def _check_rate_limit(self, client_ip: str) -> None:
        now = time.monotonic()
        window = 3600.0
        q = self._hits[client_ip]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= self.settings.stl_rate_limit_per_hour:
            raise RateLimitExceeded("Too many STL renders from this address. Please try again later.")
        q.append(now)

    async def render_or_cached(self, cfg: domain.Configuration, client_ip: str) -> bytes:
        res = domain.evaluate(cfg)
        if not res.valid:
            raise ValueError("; ".join(res.errors))

        cache_key = domain.scad_cache_key(cfg)
        cache_dir = self.settings.stl_cache_dir
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = cache_dir / f"{cache_key}.stl"
        if cache_path.exists() and cache_path.stat().st_size >= 84:
            return cache_path.read_bytes()

        self._check_rate_limit(client_ip)
        scad_text = domain.render_scad_source(cfg)
        async with self._semaphore:
            if cache_path.exists() and cache_path.stat().st_size >= 84:
                return cache_path.read_bytes()
            tmp_path = cache_dir / f"{cache_key}.tmp.stl"
            await asyncio.to_thread(self.stl_renderer, scad_text, tmp_path)
            self.render_calls += 1
            data = generate.apply_stl_watermark(
                tmp_path.read_bytes(),
                source="FREE",
                fingerprint=cache_key[:8],
            )
            tmp_path.write_bytes(data)
            tmp_path.replace(cache_path)
            return data
