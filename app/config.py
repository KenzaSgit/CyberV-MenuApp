import os
import secrets
import warnings
from datetime import timezone, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BASE_DIR / "uploads"))

_secret_env = os.getenv("SECRET_KEY", "")
if _secret_env:
    SECRET_KEY = _secret_env
else:
    SECRET_KEY = secrets.token_hex(32)
    warnings.warn(
        "[config] SECRET_KEY is not set — a random key was generated. "
        "All existing sessions will be invalidated on every restart. "
        "Set SECRET_KEY in your .env for production.",
        stacklevel=1,
    )

TZ_HOURS = int(os.getenv("TZ_OFFSET_HOURS", "1"))  # Algérie : UTC+1, sans heure d'été
LOCAL_TZ = timezone(timedelta(hours=TZ_HOURS))
COOKIE = "yummy_session"
SESSION_HOURS = 8
