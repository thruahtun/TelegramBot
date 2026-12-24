import os
from pathlib import Path


def load_env(env_path: str = ".env") -> None:
    """Load simple KEY=VALUE pairs from a .env file into os.environ."""
    path = Path(__file__).resolve().parent / env_path
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env()

def _parse_optional_int(raw: str):
    raw = raw.strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN_USER_ID = _parse_optional_int(os.environ.get("ADMIN_USER_ID", ""))
ADMIN_CHANNEL_ID = _parse_optional_int(os.environ.get("ADMIN_CHANNEL_ID", ""))
ADMIN_CHANNEL_LINK = os.environ.get("ADMIN_CHANNEL_LINK", "https://t.me/+oYIKOuQsJLMyMTM1").strip()
DB_PATH = str(Path(__file__).resolve().parent / "shop.db")

if not BOT_TOKEN:
    raise RuntimeError(
        "TELEGRAM_BOT_TOKEN is missing. Please set it in .env or as an environment variable."
    )
