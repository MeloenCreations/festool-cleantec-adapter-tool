"""Environment-driven settings for the Vacuum Adapter Shop."""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def page_lang(raw: str | None) -> str:
    """Language of a public page: English unless Dutch is explicitly requested."""
    return "nl" if str(raw or "").strip().lower() == "nl" else "en"


def home_path(lang: str) -> str:
    """Canonical homepage path: `/` in English, `/?lang=nl` in Dutch."""
    return "/?lang=nl" if lang == "nl" else "/"


def _normalize_base_path(raw: str) -> str:
    cleaned = raw.strip().rstrip("/")
    if not cleaned or cleaned == "/":
        return ""
    return cleaned if cleaned.startswith("/") else "/" + cleaned


@dataclass(frozen=True)
class Settings:
    base_path: str = "/vacuum"
    public_path_prefix: str | None = None
    public_base_url: str = "http://127.0.0.1:8000"
    mollie_webhook_base_url: str = ""
    data_dir: Path = ROOT / "data"
    mollie_api_key: str = ""
    admin_username: str = "admin"
    admin_password_hash: str = ""
    admin_password_plain: str = ""
    worker_api_token: str = ""
    resend_api_key: str = ""
    email_from: str = "MeloenCreations <orders@meloencreations.com>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    shop_company_name: str = "MeloenCreations"
    shop_owner_name: str = "Jeroen Schipper"
    shop_kvk: str = "42138346"
    shop_btw_id: str = "NL004447993B36"
    shop_address: str = "Loosduinseweg 495a, 2571 AG Den Haag, Nederland"
    shop_support_email: str = "contact@meloencreations.com"
    shop_carrier: str = "PostNL"
    shop_fit_window_days: int = 30
    openscad_binary: str = "openscad"
    render_timeout_seconds: int = 60
    render_max_retries: int = 3
    stl_rate_limit_per_hour: int = 20
    contact_min_submit_seconds: float = 3.0
    start_background_worker: bool = True

    @property
    def db_path(self) -> Path:
        return self.data_dir / "vacuum_shop.sqlite3"

    @property
    def orders_dir(self) -> Path:
        return self.data_dir / "orders"

    @property
    def stl_cache_dir(self) -> Path:
        return self.data_dir / "stl_cache"

    @property
    def external_path_prefix(self) -> str:
        if self.public_path_prefix is not None:
            return self.public_path_prefix
        return self.base_path

    def absolute_url(self, subpath: str) -> str:
        origin = self.public_base_url.rstrip("/")
        suffix = subpath if subpath.startswith("/") else "/" + subpath
        return f"{origin}{self.external_path_prefix}{suffix}"

    def webhook_url(self) -> str | None:
        origin = (self.mollie_webhook_base_url or self.public_base_url).rstrip("/")
        if not origin:
            return None
        # Mollie rejects localhost / 127.0.0.1 webhookUrl with HTTP 422 even in test mode.
        lowered = origin.lower()
        if "localhost" in lowered or "127.0.0.1" in lowered:
            return None
        return f"{origin}{self.external_path_prefix}/api/webhooks/mollie"

    def seller_dict(self) -> dict[str, object]:
        return {
            "company_name": self.shop_company_name,
            "owner_name": self.shop_owner_name,
            "address": self.shop_address,
            "kvk": self.shop_kvk,
            "btw_id": self.shop_btw_id,
            "support_email": self.shop_support_email,
            "carrier": self.shop_carrier,
            "fit_window_days": self.shop_fit_window_days,
        }

    def verify_worker_token(self, token: str) -> bool:
        if not self.worker_api_token or not token:
            return False
        return hmac.compare_digest(token.strip(), self.worker_api_token)

    def _contact_hmac_key(self) -> bytes:
        seed = (
            self.worker_api_token
            or self.admin_password_hash
            or self.admin_password_plain
            or "vacuumadapter-contact-fallback-key"
        )
        return hashlib.sha256(f"contact-form:{seed}".encode("utf-8")).digest()

    def make_contact_token(self, issued_at: int | None = None) -> str:
        ts = int(issued_at if issued_at is not None else time.time())
        sig = hmac.new(self._contact_hmac_key(), str(ts).encode("ascii"), hashlib.sha256).hexdigest()[:24]
        return f"{ts}.{sig}"

    def verify_contact_token(self, token: str, now_ts: float | None = None) -> tuple[bool, str]:
        """Verify signed timestamp token. Returns (ok, reason)."""
        raw = (token or "").strip()
        if "." not in raw:
            return False, "invalid_token"
        ts_str, sig = raw.split(".", 1)
        if not ts_str.isdigit() or len(sig) < 16:
            return False, "invalid_token"
        expected = hmac.new(self._contact_hmac_key(), ts_str.encode("ascii"), hashlib.sha256).hexdigest()[:24]
        if not hmac.compare_digest(sig, expected):
            return False, "invalid_token"
        now = float(now_ts if now_ts is not None else time.time())
        elapsed = now - int(ts_str)
        if elapsed < self.contact_min_submit_seconds:
            return False, "too_fast"
        if elapsed > 14400:  # 4 hours
            return False, "expired"
        return True, "ok"

    def verify_admin_credentials(self, username: str, password: str) -> bool:
        if not hmac.compare_digest(username, self.admin_username):
            return False
        if self.admin_password_hash:
            if self.admin_password_hash.startswith("pbkdf2_sha256:"):
                parts = self.admin_password_hash.split(":")
                if len(parts) == 4:
                    iters = int(parts[1])
                    salt = parts[2].encode("utf-8")
                    expected = parts[3].strip().lower()
                    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters).hex()
                    return hmac.compare_digest(actual, expected)
                return False
            if self.admin_password_hash.startswith("sha256:"):
                expected = self.admin_password_hash.split(":", 1)[1].strip().lower()
                actual = hashlib.sha256(password.encode("utf-8")).hexdigest().lower()
                return hmac.compare_digest(actual, expected)
            return hmac.compare_digest(password, self.admin_password_hash)
        if self.admin_password_plain:
            return hmac.compare_digest(password, self.admin_password_plain)
        return False

    @classmethod
    def from_env(cls) -> "Settings":
        raw_public_prefix = os.environ.get("PUBLIC_PATH_PREFIX")
        return cls(
            base_path=_normalize_base_path(os.environ.get("BASE_PATH", "/vacuum")),
            public_path_prefix=(
                _normalize_base_path(raw_public_prefix)
                if raw_public_prefix is not None
                else None
            ),
            public_base_url=os.environ.get("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
            mollie_webhook_base_url=os.environ.get("MOLLIE_WEBHOOK_BASE_URL", "").rstrip("/"),
            data_dir=Path(os.environ.get("DATA_DIR", str(ROOT / "data"))),
            mollie_api_key=os.environ.get("MOLLIE_API_KEY", "").strip(),
            admin_username=os.environ.get("ADMIN_USERNAME", "admin").strip(),
            admin_password_hash=os.environ.get("ADMIN_PASSWORD_HASH", "").strip(),
            admin_password_plain=os.environ.get("ADMIN_PASSWORD", "").strip(),
            worker_api_token=os.environ.get("WORKER_API_TOKEN", "").strip(),
            resend_api_key=os.environ.get("RESEND_API_KEY", "").strip(),
            email_from=os.environ.get("EMAIL_FROM", "MeloenCreations <orders@meloencreations.com>").strip(),
            smtp_host=os.environ.get("SMTP_HOST", "").strip(),
            smtp_port=int(os.environ.get("SMTP_PORT", "587")),
            smtp_username=os.environ.get("SMTP_USERNAME", "").strip(),
            smtp_password=os.environ.get("SMTP_PASSWORD", "").strip(),
            shop_company_name=os.environ.get("SHOP_COMPANY_NAME", "MeloenCreations").strip(),
            shop_owner_name=os.environ.get("SHOP_OWNER_NAME", "Jeroen Schipper").strip(),
            shop_kvk=os.environ.get("SHOP_KVK", "42138346").strip(),
            shop_btw_id=os.environ.get("SHOP_BTW_ID", "NL004447993B36").strip(),
            shop_address=os.environ.get(
                "SHOP_ADDRESS", "Loosduinseweg 495a, 2571 AG Den Haag, Nederland"
            ).strip(),
            shop_support_email=os.environ.get("SHOP_SUPPORT_EMAIL", "contact@meloencreations.com").strip(),
            shop_carrier=os.environ.get("SHOP_CARRIER", "PostNL").strip(),
            shop_fit_window_days=int(os.environ.get("SHOP_FIT_WINDOW_DAYS", "30")),
            openscad_binary=os.environ.get("OPENSCAD_BINARY", "openscad").strip(),
            render_timeout_seconds=int(os.environ.get("RENDER_TIMEOUT_SECONDS", "60")),
            render_max_retries=int(os.environ.get("RENDER_MAX_RETRIES", "3")),
            stl_rate_limit_per_hour=int(os.environ.get("STL_RATE_LIMIT_PER_HOUR", "20")),
            start_background_worker=os.environ.get("START_BACKGROUND_WORKER", "true").strip().lower()
            not in ("0", "false", "no", "off"),
        )
