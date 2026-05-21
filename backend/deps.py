"""Shared dependencies: auth, helpers, logging."""
import asyncio
import base64
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional

import bcrypt
import jwt as pyjwt
import httpx
import resend
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from config import (
    JWT_SECRET,
    JWT_ALGO,
    JWT_EXPIRE_DAYS,
    RESEND_API_KEY,
    RESEND_FROM_EMAIL,
    RESEND_FROM_NAME,
)
from db import db
from models import Product


log = logging.getLogger("stylemate")
bearer = HTTPBearer(auto_error=False)


# ---------- Time ----------
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- Passwords ----------
def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode("utf-8"), h.encode("utf-8"))
    except Exception:
        return False


# ---------- JWT ----------
def make_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=JWT_EXPIRE_DAYS),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


# ---------- Auth deps ----------
async def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
) -> Dict[str, Any]:
    if not creds:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        data = pyjwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALGO])
        user_id = data["sub"]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


async def get_admin_user(user: Dict = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ---------- Common helpers ----------
async def hydrate_product(pid: str) -> Optional[Product]:
    p = await db.products.find_one({"id": pid}, {"_id": 0})
    return Product(**p) if p else None


async def fetch_image_b64(url: str) -> Optional[str]:
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as cli:
            r = await cli.get(url)
            if r.status_code == 200:
                return base64.b64encode(r.content).decode("utf-8")
    except Exception as e:
        log.warning(f"image fetch failed: {e}")
    return None


async def send_email_safe(to_email: str, subject: str, html_content: str) -> bool:
    """Fire-and-forget email send; logs failures, never raises."""
    if not RESEND_API_KEY:
        log.warning("Resend not configured — skipping email")
        return False
    try:
        params = {
            "from": f"{RESEND_FROM_NAME} <{RESEND_FROM_EMAIL}>",
            "to": [to_email],
            "subject": subject,
            "html": html_content,
        }
        result = await asyncio.to_thread(resend.Emails.send, params)
        log.info(f"Email sent id={result.get('id') if isinstance(result, dict) else result}")
        return True
    except Exception as e:
        log.warning(f"Email send failed to {to_email}: {e}")
        return False
