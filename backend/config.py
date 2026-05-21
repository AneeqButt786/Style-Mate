"""Centralized configuration + third-party SDK initialization."""
import os
from pathlib import Path
from dotenv import load_dotenv
import resend

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

MONGO_URL: str = os.environ["MONGO_URL"]
DB_NAME: str = os.environ["DB_NAME"]
EMERGENT_LLM_KEY: str = os.environ.get("EMERGENT_LLM_KEY", "")
JWT_SECRET: str = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALGO: str = "HS256"
JWT_EXPIRE_DAYS: int = 14
STRIPE_API_KEY: str = os.environ.get("STRIPE_API_KEY", "")
RESEND_API_KEY: str = os.environ.get("RESEND_API_KEY", "")
RESEND_FROM_EMAIL: str = os.environ.get("RESEND_FROM_EMAIL", "onboarding@resend.dev")
RESEND_FROM_NAME: str = os.environ.get("RESEND_FROM_NAME", "StyleMate")
CORS_ORIGINS: str = os.environ.get("CORS_ORIGINS", "*")

if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY
