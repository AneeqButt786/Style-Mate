"""Products, reviews, recommendations, image search."""
import math
import uuid
from typing import List, Dict, Any, Optional

from fastapi import APIRouter, HTTPException, Depends

from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent

from config import EMERGENT_LLM_KEY
from db import db
from deps import get_current_user, now_iso, log
from models import Product, ReviewIn, ReviewOut, ImageSearchIn


router = APIRouter()


# ---------------- Products ----------------
@router.get("/products", response_model=List[Product])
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


@router.get("/products/facets")
async def product_facets():
    cats = [d["_id"] async for d in db.products.aggregate([{"$group": {"_id": "$category"}}])]
    brands = [d["_id"] async for d in db.products.aggregate([{"$group": {"_id": "$brand"}}])]
    colors = [d["_id"] async for d in db.products.aggregate([{"$group": {"_id": "$color"}}])]
    genders = [d["_id"] async for d in db.products.aggregate([{"$group": {"_id": "$gender"}}])]
    return {
        "categories": sorted([c for c in cats if c]),
        "brands": sorted([b for b in brands if b]),
        "colors": sorted([c for c in colors if c]),
        "genders": sorted([g for g in genders if g]),
        "sizes": ["XS", "S", "M", "L", "XL", "28", "30", "32", "34", "36"],
    }


@router.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: str):
    p = await db.products.find_one({"id": product_id}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Product not found")
    return Product(**p)


@router.get("/products/{product_id}/recommendations", response_model=List[Product])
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


# ---------------- Reviews ----------------
@router.get("/products/{product_id}/reviews", response_model=List[ReviewOut])
async def get_reviews(product_id: str):
    items = await db.reviews.find({"product_id": product_id}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return [ReviewOut(**r) for r in items]


@router.post("/products/{product_id}/reviews", response_model=ReviewOut)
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


@router.get("/products/{product_id}/rating-summary")
async def rating_summary(product_id: str):
    reviews = await db.reviews.find({"product_id": product_id}, {"_id": 0, "rating": 1}).to_list(1000)
    if not reviews:
        return {"avg_rating": 0, "count": 0}
    total = sum(r["rating"] for r in reviews)
    return {"avg_rating": round(total / len(reviews), 2), "count": len(reviews)}


# ---------------- Image search ----------------
@router.post("/search/by-image", response_model=List[Product])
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


# ---------------- For-you personalized recs ----------------
@router.get("/recommendations/for-you", response_model=List[Product])
async def for_you(limit: int = 8, user: Dict = Depends(get_current_user)):
    wishlist = await db.wishlist.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    cart = await db.cart.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    interest_pids = list({w["product_id"] for w in wishlist} | {c["product_id"] for c in cart})

    if not interest_pids:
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
