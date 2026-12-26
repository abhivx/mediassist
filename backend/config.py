import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    MAKE_API_KEY = os.getenv("MAKE_API_KEY")
    MAKE_WEBHOOK_URL = os.getenv("MAKE_WEBHOOK_URL")
    PUBLIC_API_URL = os.getenv("PUBLIC_API_URL")
    DATABASE_PATH = BASE_DIR / "mediassist.db"
    MAKE_WEBHOOK_KEY = os.getenv("MAKE_WEBHOOK_KEY")

if not Config.SECRET_KEY or not Config.MAKE_API_KEY:
    raise RuntimeError("SECRET_KEY and MAKE_API_KEY must be set in backend/.env")