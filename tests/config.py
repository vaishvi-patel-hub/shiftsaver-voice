"""Settings, read once from .env and the YAML files in config/."""
import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


def load_yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / "config" / name).read_text())


@dataclass
class Settings:
    retell_api_key: str = os.getenv("RETELL_API_KEY", "")
    from_number: str = os.getenv("RETELL_FROM_NUMBER", "")
    outbound_agent_id: str = os.getenv("RETELL_OUTBOUND_AGENT_ID", "")
    supervisor_agent_id: str = os.getenv("RETELL_SUPERVISOR_AGENT_ID", "")
    dry_run: bool = _bool("RETELL_DRY_RUN", True)
    verify_signature: bool = _bool("RETELL_VERIFY_SIGNATURE", False)
    allowed_dial_numbers: list[str] = field(default_factory=lambda: _list("ALLOWED_DIAL_NUMBERS"))
    dial_redirect_to: str = os.getenv("DIAL_REDIRECT_TO", "").strip()
    timezone: ZoneInfo = ZoneInfo(os.getenv("TIMEZONE", "America/New_York"))
    supervisor_name: str = os.getenv("SUPERVISOR_NAME", "the supervisor")
    supervisor_phone: str = os.getenv("SUPERVISOR_PHONE", "")
    sms_provider: str = os.getenv("SMS_PROVIDER", "console").strip().lower()
    twilio_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_from: str = os.getenv("TWILIO_FROM_NUMBER", "")
    supervisor_callback_number: str = os.getenv("SUPERVISOR_CALLBACK_NUMBER", "")
    data_dir: Path = ROOT / "data"
    state_dir: Path = ROOT / os.getenv("STATE_DIR", "data/state")
    ranking: dict = field(default_factory=lambda: load_yaml("ranking.yaml"))
    policy: dict = field(default_factory=lambda: load_yaml("policy.yaml"))


settings = Settings()
