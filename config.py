"""Конфигурация из .env."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "change-me-admin")
ADMIN_USER_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_USER_IDS", "").split(",")
    if x.strip().isdigit()
}

# SQLite
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = Path(os.getenv("CHATGR_DB", str(DATA_DIR / "chatgr.db")))
JSON_USERS_DIR = PROJECT_ROOT / "tg_data" / "users"

# Runtime
VERSION = "0.6.0 beta"
XP_PER_LEVEL = 100
THROTTLE_RATE = float(os.getenv("THROTTLE_RATE", "0.7"))  # сек между сообщениями
THROTTLE_BURST = int(os.getenv("THROTTLE_BURST", "3"))

# Webhook (продакшен)
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "")  # https://example.com
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhook/chatgr")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
WEBAPP_HOST = os.getenv("WEBAPP_HOST", "0.0.0.0")
WEBAPP_PORT = int(os.getenv("WEBAPP_PORT", "8080"))
USE_WEBHOOK = os.getenv("USE_WEBHOOK", "0").lower() in ("1", "true", "yes")

# Admin panel
ADMIN_HOST = os.getenv("ADMIN_HOST", "127.0.0.1")
ADMIN_PORT = int(os.getenv("ADMIN_PORT", "8000"))

# Logs
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "chatgr.log"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
