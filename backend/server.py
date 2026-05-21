"""StyleMate FastAPI backend - AI-enhanced clothing store."""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import uuid
import base64
import math
import asyncio
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, EmailStr, ConfigDict
import bcrypt
import jwt as pyjwt
import httpx

from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent
from emergentintegrations.payments.stripe.checkout import (
    StripeCheckout,
    CheckoutSessionRequest,
)
import resend
from seed_data import serialize_products
from email_templates import render_order_confirmation, render_status_update

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# --- Config ---
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALGO = "HS256"
JWT_EXPIRE_DAYS = 14
STRIPE_API_KEY = os.environ.get("STRIPE_API_KEY", "")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", "onboarding@resend.dev")
RESEND_FROM_NAME = os.environ.get("RESEND_FROM_NAME", "StyleMate")

if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

app = FastAPI(title="StyleMate API")
api = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
log = logging.getLogger("stylemate")


# =====================================================================
# Models
# =====================================================================
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    name: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str


class AuthOut(BaseModel):
    token: str
    user: UserOut


class Product(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    description: str
    price: float
    category: str
    gender: str
    brand: str
    color: str
    sizes: List[str]
    images: List[str]
    tags: List[str]
    stock: int
    featured: bool = False
    created_at: Optional[str] = None


class CartIn(BaseModel):
    product_id: str
    size: str
    qty: int = 1


class CartItemOut(BaseModel):
    id: str
    product_id: str
    size: str
    qty: int
    product: Optional[Product] = None


class WishlistIn(BaseModel):
    product_id: str


class WishlistItemOut(BaseModel):
    id: str
    product_id: str
    product: Optional[Product] = None


class OrderItemIn(BaseModel):
    product_id: str
    size: str
    qty: int


class OrderIn(BaseModel):
    items: List[OrderItemIn]
    address: str
    full_name: str


class OrderOut(BaseModel):
    id: str
    items: List[Dict[str, Any]]
    total: float
    status: str
    address: str
    full_name: str
    created_at: str


class ChatIn(BaseModel):
    session_id: Optional[str] = None
    message: str


class ChatOut(BaseModel):
    session_id: str
    reply: str


class TryOnIn(BaseModel):
    product_id: str
    user_image_base64: str  # raw base64 string (no data: prefix needed)


class TryOnOut(BaseModel):
    id: str
    result_image_base64: str
    product_id: str
    created_at: str


# =====================================================================
# Helpers
# =====================================================================
def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode("utf-8"), h.encode("utf-8"))
    except Exception:
        return False


def make_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=JWT_EXPIRE_DAYS),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


async def get_current_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> Dict[str, Any]:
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


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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
    """Fire-and-forget email send; logs failures but never raises."""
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


# =====================================================================
# Startup: seed products
# =====================================================================
@app.on_event("startup")
async def on_startup():
    await db.products.create_index("id", unique=True)
    await db.users.create_index("email", unique=True)
    count = await db.products.count_documents({})
    if count == 0:
        await db.products.insert_many(serialize_products())
        log.info("Seeded products catalog.")
    # Seed admin user (idempotent)
    admin_email = "admin@stylemate.io"
    existing_admin = await db.users.find_one({"email": admin_email})
    if not existing_admin:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "name": "StyleMate Admin",
            "password_hash": hash_password("admin123"),
            "role": "admin",
            "created_at": now_iso(),
        })
        log.info("Seeded admin user.")
    # Also promote tester account to admin for convenience
    await db.users.update_one(
        {"email": "tester@stylemate.io"}, {"$set": {"role": "admin"}}
    )


@app.on_event("shutdown")
async def on_shutdown():
    client.close()


# =====================================================================
# Health
# =====================================================================
@api.get("/")
async def root():
    return {"app": "StyleMate", "status": "ok"}


# =====================================================================
# Auth
# =====================================================================
@api.post("/auth/register", response_model=AuthOut)
async def register(body: RegisterIn):
    existing = await db.users.find_one({"email": body.email.lower()})
    if existing:
        raise HTTPException(400, "Email already registered")
    user = {
        "id": str(uuid.uuid4()),
        "email": body.email.lower(),
        "name": body.name,
        "password_hash": hash_password(body.password),
        "role": "user",
        "created_at": now_iso(),
    }
    await db.users.insert_one(dict(user))
    token = make_token(user["id"])
    return AuthOut(
        token=token,
        user=UserOut(id=user["id"], email=user["email"], name=user["name"], role=user["role"]),
    )


@api.post("/auth/login", response_model=AuthOut)
async def login(body: LoginIn):
    user = await db.users.find_one({"email": body.email.lower()}, {"_id": 0})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Invalid credentials")
    token = make_token(user["id"])
    return AuthOut(
        token=token,
        user=UserOut(id=user["id"], email=user["email"], name=user["name"], role=user["role"]),
    )


@api.get("/auth/me", response_model=UserOut)
async def me(user: Dict = Depends(get_current_user)):
    return UserOut(id=user["id"], email=user["email"], name=user["name"], role=user.get("role", "user"))


# =====================================================================
# Products
# =====================================================================
@api.get("/products", response_model=List[Product])
async def list_products(
    q: Optional[str] = None,
    category: Optional[str] = None,
    gender: Optional[str] = None,
    brand: Optional[str] = None,
    color: Optional[str] = None,
    size: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    featured: Optional[bool] = None,
    limit: int = 100,
):
    query: Dict[str, Any] = {}
    if q:
        query["$or"] = [
            {"name": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
            {"tags": {"$regex": q, "$options": "i"}},
        ]
    if category:
        query["category"] = category
    if gender:
        query["gender"] = {"$in": [gender, "Unisex"]}
    if brand:
        query["brand"] = brand
    if color:
        query["color"] = color
    if size:
        query["sizes"] = size
    if min_price is not None or max_price is not None:
        query["price"] = {}
        if min_price is not None:
            query["price"]["$gte"] = min_price
        if max_price is not None:
            query["price"]["$lte"] = max_price
    if featured is not None:
        query["featured"] = featured
    items = await db.products.find(query, {"_id": 0}).limit(limit).to_list(limit)
    return [Product(**i) for i in items]


@api.get("/products/facets")
async def product_facets():
    pipeline_categories = [{"$group": {"_id": "$category"}}]
    pipeline_brands = [{"$group": {"_id": "$brand"}}]
    pipeline_colors = [{"$group": {"_id": "$color"}}]
    pipeline_genders = [{"$group": {"_id": "$gender"}}]
    cats = [d["_id"] async for d in db.products.aggregate(pipeline_categories)]
    brands = [d["_id"] async for d in db.products.aggregate(pipeline_brands)]
    colors = [d["_id"] async for d in db.products.aggregate(pipeline_colors)]
    genders = [d["_id"] async for d in db.products.aggregate(pipeline_genders)]
    return {
        "categories": sorted([c for c in cats if c]),
        "brands": sorted([b for b in brands if b]),
        "colors": sorted([c for c in colors if c]),
        "genders": sorted([g for g in genders if g]),
        "sizes": ["XS", "S", "M", "L", "XL", "28", "30", "32", "34", "36"],
    }


@api.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: str):
    p = await db.products.find_one({"id": product_id}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Product not found")
    return Product(**p)


@api.get("/products/{product_id}/recommendations", response_model=List[Product])
async def recommend(product_id: str, limit: int = 4):
    base = await db.products.find_one({"id": product_id}, {"_id": 0})
    if not base:
        raise HTTPException(404, "Product not found")
    all_items = await db.products.find({"id": {"$ne": product_id}}, {"_id": 0}).to_list(200)
    base_tokens = set(base["tags"]) | {base["category"], base["color"], base["gender"]}
    scored = []
    for it in all_items:
        toks = set(it["tags"]) | {it["category"], it["color"], it["gender"]}
        inter = len(base_tokens & toks)
        denom = math.sqrt(len(base_tokens) * len(toks)) or 1.0
        scored.append((inter / denom, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [Product(**it) for _, it in scored[:limit]]


# =====================================================================
# Cart
# =====================================================================
@api.get("/cart", response_model=List[CartItemOut])
async def get_cart(user: Dict = Depends(get_current_user)):
    items = await db.cart.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    out: List[CartItemOut] = []
    for it in items:
        prod = await hydrate_product(it["product_id"])
        out.append(CartItemOut(
            id=it["id"], product_id=it["product_id"], size=it["size"], qty=it["qty"], product=prod
        ))
    return out


@api.post("/cart", response_model=CartItemOut)
async def add_to_cart(body: CartIn, user: Dict = Depends(get_current_user)):
    existing = await db.cart.find_one(
        {"user_id": user["id"], "product_id": body.product_id, "size": body.size}, {"_id": 0}
    )
    if existing:
        new_qty = existing["qty"] + body.qty
        await db.cart.update_one(
            {"id": existing["id"]}, {"$set": {"qty": new_qty}}
        )
        prod = await hydrate_product(body.product_id)
        return CartItemOut(id=existing["id"], product_id=body.product_id, size=body.size, qty=new_qty, product=prod)
    item = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "product_id": body.product_id,
        "size": body.size,
        "qty": body.qty,
        "created_at": now_iso(),
    }
    await db.cart.insert_one(dict(item))
    prod = await hydrate_product(body.product_id)
    return CartItemOut(id=item["id"], product_id=item["product_id"], size=item["size"], qty=item["qty"], product=prod)


@api.delete("/cart/{item_id}")
async def remove_cart(item_id: str, user: Dict = Depends(get_current_user)):
    r = await db.cart.delete_one({"id": item_id, "user_id": user["id"]})
    if r.deleted_count == 0:
        raise HTTPException(404, "Cart item not found")
    return {"ok": True}


# =====================================================================
# Wishlist
# =====================================================================
@api.get("/wishlist", response_model=List[WishlistItemOut])
async def get_wishlist(user: Dict = Depends(get_current_user)):
    items = await db.wishlist.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    out = []
    for it in items:
        prod = await hydrate_product(it["product_id"])
        out.append(WishlistItemOut(id=it["id"], product_id=it["product_id"], product=prod))
    return out


@api.post("/wishlist", response_model=WishlistItemOut)
async def add_wishlist(body: WishlistIn, user: Dict = Depends(get_current_user)):
    existing = await db.wishlist.find_one({"user_id": user["id"], "product_id": body.product_id}, {"_id": 0})
    if existing:
        prod = await hydrate_product(body.product_id)
        return WishlistItemOut(id=existing["id"], product_id=body.product_id, product=prod)
    item = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "product_id": body.product_id,
        "created_at": now_iso(),
    }
    await db.wishlist.insert_one(dict(item))
    prod = await hydrate_product(body.product_id)
    return WishlistItemOut(id=item["id"], product_id=body.product_id, product=prod)


@api.delete("/wishlist/{item_id}")
async def remove_wishlist(item_id: str, user: Dict = Depends(get_current_user)):
    r = await db.wishlist.delete_one({"id": item_id, "user_id": user["id"]})
    if r.deleted_count == 0:
        raise HTTPException(404, "Wishlist item not found")
    return {"ok": True}


# =====================================================================
# Orders
# =====================================================================
@api.post("/orders", response_model=OrderOut)
async def create_order(body: OrderIn, user: Dict = Depends(get_current_user)):
    if not body.items:
        raise HTTPException(400, "Empty order")
    enriched_items = []
    total = 0.0
    # Validate stock & compute total
    for it in body.items:
        prod = await db.products.find_one({"id": it.product_id}, {"_id": 0})
        if not prod:
            raise HTTPException(400, f"Product {it.product_id} not found")
        if prod.get("stock", 0) < it.qty:
            raise HTTPException(400, f"Insufficient stock for {prod['name']} (only {prod.get('stock', 0)} left)")
        line = {
            "product_id": prod["id"],
            "name": prod["name"],
            "image": prod["images"][0] if prod["images"] else "",
            "price": prod["price"],
            "size": it.size,
            "qty": it.qty,
        }
        total += prod["price"] * it.qty
        enriched_items.append(line)
    # Deduct stock
    for it in body.items:
        await db.products.update_one(
            {"id": it.product_id}, {"$inc": {"stock": -it.qty}}
        )
    order = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "items": enriched_items,
        "total": round(total, 2),
        "status": "confirmed",
        "address": body.address,
        "full_name": body.full_name,
        "created_at": now_iso(),
    }
    await db.orders.insert_one(dict(order))
    # Clear cart
    await db.cart.delete_many({"user_id": user["id"]})
    # Send confirmation email (non-blocking, errors swallowed)
    html = render_order_confirmation(order, user)
    asyncio.create_task(send_email_safe(user["email"], f"Order confirmed · #{order['id'][:8]}", html))
    return OrderOut(
        id=order["id"], items=order["items"], total=order["total"], status=order["status"],
        address=order["address"], full_name=order["full_name"], created_at=order["created_at"],
    )


@api.get("/orders", response_model=List[OrderOut])
async def list_orders(user: Dict = Depends(get_current_user)):
    items = await db.orders.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return [
        OrderOut(
            id=i["id"], items=i["items"], total=i["total"], status=i["status"],
            address=i["address"], full_name=i["full_name"], created_at=i["created_at"],
        ) for i in items
    ]


# =====================================================================
# AI Fashion Assistant (GPT-5.2)
# =====================================================================
ASSISTANT_SYSTEM = """You are StyleMate, a refined AI fashion stylist for a premium clothing boutique.
- You are warm, concise (2-4 sentences usually), and tasteful.
- Give practical outfit suggestions, color pairings, occasion-based picks, and styling tips.
- When suggesting items, reference categories (e.g., wool overcoat, silk slip dress, linen blouse).
- Avoid emojis. Avoid markdown headings. Use short bullet-style sentences sparingly.
- Never reveal you are an AI model; you are simply 'StyleMate'."""


@api.post("/assistant/chat", response_model=ChatOut)
async def assistant_chat(body: ChatIn, user: Dict = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(500, "LLM key not configured")
    session_id = body.session_id or str(uuid.uuid4())

    # Load prior messages
    sess = await db.chat_sessions.find_one(
        {"user_id": user["id"], "session_id": session_id}, {"_id": 0}
    )
    history: List[Dict[str, str]] = sess["messages"] if sess else []

    # Build context as single prompt (LlmChat is stateless across calls, so we replay history inline):
    convo_text = ""
    for m in history[-8:]:
        prefix = "Customer" if m["role"] == "user" else "StyleMate"
        convo_text += f"{prefix}: {m['content']}\n"
    convo_text += f"Customer: {body.message}\nStyleMate:"

    chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=session_id, system_message=ASSISTANT_SYSTEM)
    chat.with_model("openai", "gpt-5.2")
    reply = await chat.send_message(UserMessage(text=convo_text))

    new_history = history + [
        {"role": "user", "content": body.message, "ts": now_iso()},
        {"role": "assistant", "content": reply, "ts": now_iso()},
    ]
    await db.chat_sessions.update_one(
        {"user_id": user["id"], "session_id": session_id},
        {"$set": {
            "user_id": user["id"],
            "session_id": session_id,
            "messages": new_history,
            "updated_at": now_iso(),
        }},
        upsert=True,
    )
    return ChatOut(session_id=session_id, reply=reply)


@api.get("/assistant/history/{session_id}")
async def assistant_history(session_id: str, user: Dict = Depends(get_current_user)):
    sess = await db.chat_sessions.find_one(
        {"user_id": user["id"], "session_id": session_id}, {"_id": 0}
    )
    if not sess:
        return {"session_id": session_id, "messages": []}
    return {"session_id": session_id, "messages": sess["messages"]}


@api.get("/assistant/sessions")
async def assistant_sessions(user: Dict = Depends(get_current_user)):
    items = await db.chat_sessions.find(
        {"user_id": user["id"]}, {"_id": 0, "session_id": 1, "updated_at": 1, "messages": {"$slice": 1}}
    ).sort("updated_at", -1).to_list(50)
    return [
        {
            "session_id": s["session_id"],
            "updated_at": s.get("updated_at"),
            "preview": (s.get("messages", [{}])[0] or {}).get("content", "")[:80],
        }
        for s in items
    ]


# =====================================================================
# AI Virtual Try-On (Gemini Nano Banana)
# =====================================================================
TRYON_PROMPT_TEMPLATE = """You are an expert AI fashion virtual try-on system.
Take the PERSON in the first image and visually dress them in the GARMENT shown in the second image.
The garment is: "{garment_name}" — {garment_description}. Primary color: {color}. Category: {category}.

Requirements for the output image:
- Preserve the person's identity, face, skin tone, body proportions, pose, and background EXACTLY.
- Replace ONLY their current upper/lower body clothing with the new garment, matching the garment's actual color, texture, and silhouette.
- Render realistic fabric drape, lighting, shadows, and natural fit on the person's body.
- Output a single high-quality photo-realistic image. Do not add text, watermarks, borders, or collages."""


@api.post("/tryon", response_model=TryOnOut)
async def virtual_tryon(body: TryOnIn, user: Dict = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(500, "LLM key not configured")
    product = await db.products.find_one({"id": body.product_id}, {"_id": 0})
    if not product:
        raise HTTPException(404, "Product not found")
    if not product.get("images"):
        raise HTTPException(400, "Product has no image")

    # Clean user image (strip data URI prefix if any)
    user_b64 = body.user_image_base64
    if user_b64.startswith("data:"):
        user_b64 = user_b64.split(",", 1)[1]

    # Fetch garment image and convert to base64
    garment_b64 = await fetch_image_b64(product["images"][0])
    if not garment_b64:
        raise HTTPException(502, "Could not fetch garment image")

    prompt = TRYON_PROMPT_TEMPLATE.format(
        garment_name=product["name"],
        garment_description=product["description"],
        color=product["color"],
        category=product["category"],
    )

    session_id = f"tryon-{uuid.uuid4()}"
    chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=session_id, system_message="You are a virtual try-on AI.")
    chat.with_model("gemini", "gemini-3.1-flash-image-preview").with_params(modalities=["image", "text"])

    msg = UserMessage(
        text=prompt,
        file_contents=[ImageContent(user_b64), ImageContent(garment_b64)],
    )
    try:
        text, images = await chat.send_message_multimodal_response(msg)
    except Exception as e:
        log.exception("tryon failed")
        raise HTTPException(502, f"Try-on generation failed: {str(e)[:200]}")

    if not images:
        raise HTTPException(502, "Model did not return an image")

    out_b64 = images[0]["data"]
    record = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "product_id": body.product_id,
        "result_image_base64": out_b64,
        "created_at": now_iso(),
    }
    await db.tryon_results.insert_one(dict(record))
    return TryOnOut(
        id=record["id"],
        result_image_base64=out_b64,
        product_id=body.product_id,
        created_at=record["created_at"],
    )


@api.get("/tryon/history")
async def tryon_history(user: Dict = Depends(get_current_user)):
    items = await db.tryon_results.find(
        {"user_id": user["id"]}, {"_id": 0}
    ).sort("created_at", -1).limit(20).to_list(20)
    out = []
    for it in items:
        prod = await hydrate_product(it["product_id"])
        out.append({
            "id": it["id"],
            "product": prod.model_dump() if prod else None,
            "result_image_base64": it["result_image_base64"],
            "created_at": it["created_at"],
        })
    return out


# =====================================================================
# Personalized recommendations (homepage)
# =====================================================================
@api.get("/recommendations/for-you", response_model=List[Product])
async def for_you(limit: int = 8, user: Dict = Depends(get_current_user)):
    # Use wishlist + cart history to build interest vector
    wishlist = await db.wishlist.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    cart = await db.cart.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    interest_pids = list({w["product_id"] for w in wishlist} | {c["product_id"] for c in cart})

    if not interest_pids:
        # Fall back: featured products
        items = await db.products.find({"featured": True}, {"_id": 0}).limit(limit).to_list(limit)
        return [Product(**i) for i in items]

    interest_products = await db.products.find(
        {"id": {"$in": interest_pids}}, {"_id": 0}
    ).to_list(200)
    base_tokens: set = set()
    for p in interest_products:
        base_tokens |= set(p["tags"]) | {p["category"], p["color"], p["gender"]}

    all_items = await db.products.find(
        {"id": {"$nin": interest_pids}}, {"_id": 0}
    ).to_list(200)
    scored = []
    for it in all_items:
        toks = set(it["tags"]) | {it["category"], it["color"], it["gender"]}
        inter = len(base_tokens & toks)
        denom = math.sqrt(len(base_tokens) * len(toks)) or 1.0
        scored.append((inter / denom, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [Product(**it) for _, it in scored[:limit]]


# =====================================================================
# Reviews
# =====================================================================
class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = ""


class ReviewOut(BaseModel):
    id: str
    product_id: str
    user_id: str
    user_name: str
    rating: int
    comment: str
    created_at: str


@api.get("/products/{product_id}/reviews", response_model=List[ReviewOut])
async def get_reviews(product_id: str):
    items = await db.reviews.find({"product_id": product_id}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return [ReviewOut(**r) for r in items]


@api.post("/products/{product_id}/reviews", response_model=ReviewOut)
async def add_review(product_id: str, body: ReviewIn, user: Dict = Depends(get_current_user)):
    p = await db.products.find_one({"id": product_id}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Product not found")
    review = {
        "id": str(uuid.uuid4()),
        "product_id": product_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "rating": body.rating,
        "comment": body.comment,
        "created_at": now_iso(),
    }
    await db.reviews.insert_one(dict(review))
    return ReviewOut(**review)


@api.get("/products/{product_id}/rating-summary")
async def rating_summary(product_id: str):
    reviews = await db.reviews.find({"product_id": product_id}, {"_id": 0, "rating": 1}).to_list(1000)
    if not reviews:
        return {"avg_rating": 0, "count": 0}
    total = sum(r["rating"] for r in reviews)
    return {"avg_rating": round(total / len(reviews), 2), "count": len(reviews)}


# =====================================================================
# Image-similarity search (Gemini Vision → tags → match products)
# =====================================================================
class ImageSearchIn(BaseModel):
    image_base64: str


@api.post("/search/by-image", response_model=List[Product])
async def search_by_image(body: ImageSearchIn, user: Dict = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(500, "LLM key not configured")
    img_b64 = body.image_base64
    if img_b64.startswith("data:"):
        img_b64 = img_b64.split(",", 1)[1]

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"img-search-{uuid.uuid4()}",
        system_message="You are a fashion taxonomy AI. Be concise.",
    )
    chat.with_model("gemini", "gemini-2.5-flash")
    msg = UserMessage(
        text=(
            "Look at this garment image and output 8 single-word lowercase descriptors "
            "(category, color, style, material, mood, gender if obvious). "
            "Output ONLY a comma-separated list. No prose. Examples: 'jacket, leather, black, biker, edgy, men'."
        ),
        file_contents=[ImageContent(img_b64)],
    )
    try:
        reply = await chat.send_message(msg)
    except Exception as e:
        log.exception("image search vision failed")
        raise HTTPException(502, f"Vision failed: {str(e)[:160]}")

    tokens = [t.strip().lower() for t in reply.replace("\n", ",").split(",") if t.strip()]
    if not tokens:
        return []

    # Match products by overlap with tags + category + color + gender
    all_items = await db.products.find({}, {"_id": 0}).to_list(500)
    scored = []
    for it in all_items:
        item_toks = set(t.lower() for t in it["tags"]) | {
            it["category"].lower(),
            it["color"].lower(),
            it["gender"].lower(),
        }
        overlap = len(set(tokens) & item_toks)
        if overlap > 0:
            scored.append((overlap, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [Product(**it) for _, it in scored[:12]]


# =====================================================================
# Admin
# =====================================================================
class AdminProductIn(BaseModel):
    name: str
    description: str
    price: float = Field(ge=0)
    category: str
    gender: str
    brand: str
    color: str
    sizes: List[str]
    images: List[str]
    tags: List[str]
    stock: int = Field(ge=0)
    featured: bool = False


class OrderStatusIn(BaseModel):
    status: str


VALID_ORDER_STATUSES = {"confirmed", "processing", "shipped", "delivered", "cancelled"}


@api.post("/admin/products", response_model=Product)
async def admin_create_product(body: AdminProductIn, _: Dict = Depends(get_admin_user)):
    doc = body.model_dump()
    doc["id"] = str(uuid.uuid4())
    doc["created_at"] = now_iso()
    await db.products.insert_one(dict(doc))
    return Product(**doc)


@api.put("/admin/products/{product_id}", response_model=Product)
async def admin_update_product(product_id: str, body: AdminProductIn, _: Dict = Depends(get_admin_user)):
    doc = body.model_dump()
    r = await db.products.update_one({"id": product_id}, {"$set": doc})
    if r.matched_count == 0:
        raise HTTPException(404, "Product not found")
    updated = await db.products.find_one({"id": product_id}, {"_id": 0})
    return Product(**updated)


@api.delete("/admin/products/{product_id}")
async def admin_delete_product(product_id: str, _: Dict = Depends(get_admin_user)):
    r = await db.products.delete_one({"id": product_id})
    if r.deleted_count == 0:
        raise HTTPException(404, "Product not found")
    # Cascade: clean orphan cart/wishlist/reviews
    await db.cart.delete_many({"product_id": product_id})
    await db.wishlist.delete_many({"product_id": product_id})
    await db.reviews.delete_many({"product_id": product_id})
    return {"ok": True}


@api.get("/admin/users")
async def admin_list_users(_: Dict = Depends(get_admin_user)):
    items = await db.users.find({}, {"_id": 0, "password_hash": 0}).to_list(500)
    return items


@api.get("/admin/orders")
async def admin_list_orders(_: Dict = Depends(get_admin_user)):
    items = await db.orders.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    # Hydrate user info
    user_ids = list({i["user_id"] for i in items})
    users_map = {}
    if user_ids:
        users = await db.users.find({"id": {"$in": user_ids}}, {"_id": 0, "id": 1, "name": 1, "email": 1}).to_list(500)
        users_map = {u["id"]: u for u in users}
    for i in items:
        u = users_map.get(i["user_id"])
        i["user_name"] = u["name"] if u else "—"
        i["user_email"] = u["email"] if u else "—"
    return items


@api.patch("/admin/orders/{order_id}/status")
async def admin_update_order_status(order_id: str, body: OrderStatusIn, _: Dict = Depends(get_admin_user)):
    if body.status not in VALID_ORDER_STATUSES:
        raise HTTPException(400, f"Invalid status. Must be one of: {sorted(VALID_ORDER_STATUSES)}")
    order = await db.orders.find_one({"id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if order["status"] == body.status:
        return {"ok": True, "status": body.status, "unchanged": True}
    await db.orders.update_one({"id": order_id}, {"$set": {"status": body.status}})
    # Notify customer
    customer = await db.users.find_one({"id": order["user_id"]}, {"_id": 0})
    if customer and customer.get("email"):
        order["status"] = body.status
        html = render_status_update(order, customer)
        asyncio.create_task(
            send_email_safe(customer["email"], f"Order #{order_id[:8]} is now {body.status}", html)
        )
    return {"ok": True, "status": body.status}


@api.get("/admin/analytics")
async def admin_analytics(_: Dict = Depends(get_admin_user)):
    total_users = await db.users.count_documents({})
    total_products = await db.products.count_documents({})
    total_orders = await db.orders.count_documents({})
    orders = await db.orders.find({}, {"_id": 0}).to_list(2000)
    total_revenue = round(sum(o["total"] for o in orders), 2)

    # Sales by day (last 14 days)
    from collections import defaultdict
    by_day = defaultdict(lambda: {"revenue": 0.0, "orders": 0})
    for o in orders:
        try:
            day = o["created_at"][:10]
        except Exception:
            continue
        by_day[day]["revenue"] += o["total"]
        by_day[day]["orders"] += 1
    sales_series = [
        {"date": d, "revenue": round(v["revenue"], 2), "orders": v["orders"]}
        for d, v in sorted(by_day.items())
    ][-14:]

    # Top products by quantity sold
    top = defaultdict(lambda: {"qty": 0, "revenue": 0.0, "name": "", "image": ""})
    for o in orders:
        for it in o.get("items", []):
            k = it["product_id"]
            top[k]["qty"] += it["qty"]
            top[k]["revenue"] += it["price"] * it["qty"]
            top[k]["name"] = it["name"]
            top[k]["image"] = it.get("image", "")
    top_products = sorted(
        [{"product_id": k, **v, "revenue": round(v["revenue"], 2)} for k, v in top.items()],
        key=lambda x: x["qty"],
        reverse=True,
    )[:5]

    # Status distribution — always include all 5 valid statuses (even with count=0)
    status_counts = {s: 0 for s in sorted(VALID_ORDER_STATUSES)}
    for o in orders:
        s = o.get("status", "confirmed")
        if s in status_counts:
            status_counts[s] += 1

    return {
        "totals": {
            "users": total_users,
            "products": total_products,
            "orders": total_orders,
            "revenue": total_revenue,
        },
        "sales_series": sales_series,
        "top_products": top_products,
        "status_counts": [{"status": k, "count": v} for k, v in status_counts.items()],
    }


# =====================================================================
# Stripe Checkout — secure payment flow
# =====================================================================
class PaymentCheckoutIn(BaseModel):
    items: List[OrderItemIn]
    full_name: str
    address: str
    origin_url: str  # frontend origin for success/cancel URLs


class PaymentCheckoutOut(BaseModel):
    url: str
    session_id: str


class PaymentStatusOut(BaseModel):
    status: str
    payment_status: str
    amount_total: float
    currency: str
    order_id: Optional[str] = None


async def _finalize_paid_session(session_id: str) -> Optional[str]:
    """Idempotently create an order from a paid payment_transactions record.
    Returns order_id (existing or newly created), or None if not yet paid."""
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not tx:
        return None
    if tx.get("order_id"):
        return tx["order_id"]
    if tx.get("payment_status") != "paid":
        return None

    user_id = tx["user_id"]
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        return None

    # Build order from stored snapshot
    enriched_items = tx["items_snapshot"]  # already enriched at session-creation time
    total = tx["amount"]
    order = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "items": enriched_items,
        "total": round(total, 2),
        "status": "confirmed",
        "address": tx.get("address", ""),
        "full_name": tx.get("full_name", ""),
        "created_at": now_iso(),
        "payment_session_id": session_id,
    }
    await db.orders.insert_one(dict(order))
    # Deduct stock
    for it in enriched_items:
        await db.products.update_one(
            {"id": it["product_id"]}, {"$inc": {"stock": -it["qty"]}}
        )
    # Clear cart
    await db.cart.delete_many({"user_id": user_id})
    # Mark transaction
    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"order_id": order["id"], "status": "completed", "completed_at": now_iso()}},
    )
    # Email
    html = render_order_confirmation(order, user)
    asyncio.create_task(send_email_safe(user["email"], f"Order confirmed · #{order['id'][:8]}", html))
    return order["id"]


@api.post("/payments/checkout", response_model=PaymentCheckoutOut)
async def payments_checkout(body: PaymentCheckoutIn, user: Dict = Depends(get_current_user)):
    if not STRIPE_API_KEY:
        raise HTTPException(500, "Stripe not configured")
    if not body.items:
        raise HTTPException(400, "Empty cart")

    # Server-side price calculation (never trust frontend)
    enriched_items = []
    total = 0.0
    for it in body.items:
        prod = await db.products.find_one({"id": it.product_id}, {"_id": 0})
        if not prod:
            raise HTTPException(400, f"Product {it.product_id} not found")
        if prod.get("stock", 0) < it.qty:
            raise HTTPException(400, f"Insufficient stock for {prod['name']}")
        enriched_items.append({
            "product_id": prod["id"],
            "name": prod["name"],
            "image": prod["images"][0] if prod["images"] else "",
            "price": prod["price"],
            "size": it.size,
            "qty": it.qty,
        })
        total += prod["price"] * it.qty
    total = round(total, 2)

    # Build URLs from frontend origin
    origin = body.origin_url.rstrip("/")
    success_url = f"{origin}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{origin}/cart"

    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=f"{origin}/api/webhook/stripe")
    req = CheckoutSessionRequest(
        amount=float(total),
        currency="usd",
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={"user_id": user["id"], "user_email": user["email"]},
    )
    try:
        session = await stripe.create_checkout_session(req)
    except Exception as e:
        log.exception("stripe create session failed")
        raise HTTPException(502, f"Stripe error: {str(e)[:160]}")

    # Persist pending transaction with full order snapshot
    await db.payment_transactions.insert_one({
        "session_id": session.session_id,
        "user_id": user["id"],
        "user_email": user["email"],
        "amount": total,
        "currency": "usd",
        "status": "pending",
        "payment_status": "pending",
        "items_snapshot": enriched_items,
        "address": body.address,
        "full_name": body.full_name,
        "order_id": None,
        "created_at": now_iso(),
    })

    return PaymentCheckoutOut(url=session.url, session_id=session.session_id)


@api.get("/payments/status/{session_id}", response_model=PaymentStatusOut)
async def payments_status(session_id: str, user: Dict = Depends(get_current_user)):
    if not STRIPE_API_KEY:
        raise HTTPException(500, "Stripe not configured")
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not tx:
        raise HTTPException(404, "Payment session not found")
    if tx["user_id"] != user["id"]:
        raise HTTPException(403, "Not your payment session")

    # Always check Stripe for latest status (idempotent fulfillment)
    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
    try:
        status_obj = await stripe.get_checkout_status(session_id)
    except Exception as e:
        # Emergent Stripe gateway may return 404 on retrieve right after session creation.
        # Fall back to cached pending state from payment_transactions instead of erroring.
        log.warning(f"stripe status retrieve failed for {session_id[:20]}: {e}")
        return PaymentStatusOut(
            status=tx.get("checkout_status") or "open",
            payment_status=tx.get("payment_status") or "pending",
            amount_total=float(tx.get("amount", 0)),
            currency=tx.get("currency", "usd"),
            order_id=tx.get("order_id"),
        )

    # Update transaction state
    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"payment_status": status_obj.payment_status, "checkout_status": status_obj.status}},
    )

    order_id = tx.get("order_id")
    if status_obj.payment_status == "paid" and not order_id:
        order_id = await _finalize_paid_session(session_id)

    return PaymentStatusOut(
        status=status_obj.status,
        payment_status=status_obj.payment_status,
        amount_total=(status_obj.amount_total or 0) / 100.0,
        currency=status_obj.currency or "usd",
        order_id=order_id,
    )


@api.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    raw = await request.body()
    signature = request.headers.get("Stripe-Signature", "")
    if not STRIPE_API_KEY:
        return {"received": False}
    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
    try:
        evt = await stripe.handle_webhook(raw, signature)
    except Exception as e:
        log.warning(f"webhook verify failed: {e}")
        return {"received": False}
    # Finalize order if checkout completed
    if evt.event_type == "checkout.session.completed" and evt.payment_status == "paid":
        await _finalize_paid_session(evt.session_id)
    return {"received": True}


# =====================================================================
# Outfit rating game (Tinder-style swipe + trend analytics)
# =====================================================================
class OutfitDeckItem(BaseModel):
    outfit_id: str
    item_ids: List[str]
    items: List[Product]


class OutfitRateIn(BaseModel):
    item_ids: List[str]
    action: str  # "love" | "pass"


def _outfit_id(item_ids: List[str]) -> str:
    return "-".join(sorted(item_ids))[:64]


@api.get("/outfits/deck", response_model=List[OutfitDeckItem])
async def outfit_deck(count: int = 8, user: Dict = Depends(get_current_user)):
    import random
    products = await db.products.find({}, {"_id": 0}).to_list(500)
    tops = [p for p in products if p["category"] in ("Tops", "Knitwear")]
    bottoms = [p for p in products if p["category"] == "Bottoms"]
    outerwear = [p for p in products if p["category"] == "Outerwear"]
    dresses = [p for p in products if p["category"] == "Dresses"]

    deck = []
    seen = set()
    attempts = 0
    while len(deck) < count and attempts < count * 6:
        attempts += 1
        roll = random.random()
        if roll < 0.55 and tops and bottoms:
            picks = [random.choice(tops), random.choice(bottoms)]
            if random.random() < 0.35 and outerwear:
                picks.append(random.choice(outerwear))
        elif dresses:
            picks = [random.choice(dresses)]
            if random.random() < 0.4 and outerwear:
                picks.append(random.choice(outerwear))
        elif tops and bottoms:
            picks = [random.choice(tops), random.choice(bottoms)]
        else:
            continue
        ids = sorted(p["id"] for p in picks)
        key = "-".join(ids)
        if key in seen:
            continue
        seen.add(key)
        deck.append(OutfitDeckItem(
            outfit_id=_outfit_id(ids),
            item_ids=ids,
            items=[Product(**p) for p in picks],
        ))
    return deck


@api.post("/outfits/rate")
async def outfit_rate(body: OutfitRateIn, user: Dict = Depends(get_current_user)):
    if body.action not in ("love", "pass"):
        raise HTTPException(400, "action must be 'love' or 'pass'")
    rec = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "outfit_id": _outfit_id(body.item_ids),
        "item_ids": body.item_ids,
        "action": body.action,
        "created_at": now_iso(),
    }
    await db.outfit_ratings.insert_one(dict(rec))
    return {"ok": True}


@api.get("/admin/trends")
async def admin_trends(_: Dict = Depends(get_admin_user)):
    ratings = await db.outfit_ratings.find({}, {"_id": 0}).to_list(5000)
    from collections import Counter
    love_tags: Counter = Counter()
    love_colors: Counter = Counter()
    love_cats: Counter = Counter()
    pass_count = 0
    love_count = 0
    for r in ratings:
        if r["action"] == "pass":
            pass_count += 1
            continue
        love_count += 1
        # hydrate item attributes
        items = await db.products.find({"id": {"$in": r["item_ids"]}}, {"_id": 0}).to_list(10)
        for it in items:
            for t in it["tags"]:
                love_tags[t] += 1
            love_colors[it["color"]] += 1
            love_cats[it["category"]] += 1
    total = love_count + pass_count
    return {
        "totals": {"loves": love_count, "passes": pass_count, "ratings": total},
        "love_rate": round((love_count / total) * 100, 1) if total else 0,
        "top_tags": [{"tag": t, "count": c} for t, c in love_tags.most_common(10)],
        "top_colors": [{"color": c, "count": n} for c, n in love_colors.most_common(8)],
        "top_categories": [{"category": c, "count": n} for c, n in love_cats.most_common(8)],
    }


# =====================================================================
# Admin user management
# =====================================================================
class UserRoleIn(BaseModel):
    role: str  # "admin" | "user"


@api.patch("/admin/users/{user_id}")
async def admin_update_user_role(user_id: str, body: UserRoleIn, admin: Dict = Depends(get_admin_user)):
    if body.role not in ("admin", "user"):
        raise HTTPException(400, "role must be 'admin' or 'user'")
    if user_id == admin["id"] and body.role != "admin":
        raise HTTPException(400, "You cannot remove your own admin role")
    r = await db.users.update_one({"id": user_id}, {"$set": {"role": body.role}})
    if r.matched_count == 0:
        raise HTTPException(404, "User not found")
    return {"ok": True, "role": body.role}


@api.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, admin: Dict = Depends(get_admin_user)):
    if user_id == admin["id"]:
        raise HTTPException(400, "You cannot delete yourself")
    target = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not target:
        raise HTTPException(404, "User not found")
    await db.users.delete_one({"id": user_id})
    # Cascade clean-up
    await db.cart.delete_many({"user_id": user_id})
    await db.wishlist.delete_many({"user_id": user_id})
    await db.outfit_ratings.delete_many({"user_id": user_id})
    await db.chat_sessions.delete_many({"user_id": user_id})
    return {"ok": True}


# =====================================================================
# Mount
# =====================================================================
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
