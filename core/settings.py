import os
from typing import List, Optional

from dotenv import load_dotenv

load_dotenv()


def get_env(key: str, default: Optional[str] = None) -> Optional[str]:
    return os.getenv(key, default)


FLASK_ENV = get_env("FLASK_ENV", "production")
SECRET_KEY = get_env("SECRET_KEY", "dev-secret-please-change")
_raw_allowed_origins = get_env("ALLOWED_ORIGINS", "") or ""
ALLOWED_ORIGINS: List[str] = [origin.strip() for origin in _raw_allowed_origins.split(",") if origin.strip()]
SESSION_COOKIE_SECURE = (get_env("SESSION_COOKIE_SECURE", "false") or "").strip().lower() in {"1", "true", "yes", "on"}
DATABASE_URL = get_env("DATABASE_URL", "sqlite:///financas.db")

# SMTP / Email Configuration
SMTP_SERVER = get_env("SMTP_SERVER", "")
SMTP_PORT = int(get_env("SMTP_PORT", "587"))
SMTP_USER = get_env("SMTP_USER", "")
SMTP_PASSWORD = get_env("SMTP_PASSWORD", "")
EMAIL_FROM = get_env("EMAIL_FROM", "")
