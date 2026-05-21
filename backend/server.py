"""StyleMate FastAPI backend - AI-enhanced clothing store."""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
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
from seed_data import serialize_products

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# --- Config ---
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALGO = "HS256"
JWT_EXPIRE_DAYS = 14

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
    for it in body.items:
        prod = await db.products.find_one({"id": it.product_id}, {"_id": 0})
        if not prod:
            raise HTTPException(400, f"Product {it.product_id} not found")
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

    chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=session_id, system_message=ASSISTANT_SYSTEM)
    chat.with_model("openai", "gpt-5.2")
    # Replay history so model has context (LlmChat is stateless across runs)
    for m in history:
        if m["role"] == "user":
            await chat.send_message(UserMessage(text=m["content"]))
            # NOTE: LlmChat appends model reply too; we don't actually want to re-call API
            # Instead, just build a single context string approach:
            break

    # Build context as single prompt:
    convo_text = ""
    for m in history[-8:]:
        prefix = "Customer" if m["role"] == "user" else "StyleMate"
        convo_text += f"{prefix}: {m['content']}\n"
    convo_text += f"Customer: {body.message}\nStyleMate:"

    fresh = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=session_id, system_message=ASSISTANT_SYSTEM)
    fresh.with_model("openai", "gpt-5.2")
    reply = await fresh.send_message(UserMessage(text=convo_text))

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
