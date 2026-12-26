import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
    MONGO_DB = os.getenv("MONGO_DB", "earthscape")
    SESSION_COOKIE_HTTPONLY = True            # JavaScript cannot read the cookie
    SESSION_COOKIE_SAMESITE = "Lax"           # limits cross-site requests
    SESSION_COOKIE_SECURE = os.getenv("COOKIE_SECURE") == "true"  # true with HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    MAX_CONTENT_LENGTH = 16 * 1024            # reject large request bodies
