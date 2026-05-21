"""AI features: assistant chat, virtual try-on, outfit rating game."""
import asyncio
import random
import uuid
from typing import List, Dict

from fastapi import APIRouter, HTTPException, Depends

from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent

from config import EMERGENT_LLM_KEY
from db import db
from deps import get_current_user, now_iso, hydrate_product, fetch_image_b64, log
from models import (
    ChatIn,
    ChatOut,
    TryOnIn,
    TryOnOut,
    OutfitDeckItem,
    OutfitRateIn,
    Product,
)


router = APIRouter()


# ---------------- AI Fashion Assistant ----------------
ASSISTANT_SYSTEM = """You are StyleMate, a refined AI fashion stylist for a premium clothing boutique.
- You are warm, concise (2-4 sentences usually), and tasteful.
- Give practical outfit suggestions, color pairings, occasion-based picks, and styling tips.
- When suggesting items, reference categories (e.g., wool overcoat, silk slip dress, linen blouse).
- Avoid emojis. Avoid markdown headings. Use short bullet-style sentences sparingly.
- Never reveal you are an AI model; you are simply 'StyleMate'."""


@router.post("/assistant/chat", response_model=ChatOut)
async def assistant_chat(body: ChatIn, user: Dict = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(500, "LLM key not configured")
    session_id = body.session_id or str(uuid.uuid4())

    sess = await db.chat_sessions.find_one(
        {"user_id": user["id"], "session_id": session_id}, {"_id": 0}
    )
    history = sess["messages"] if sess else []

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
        {
            "$set": {
                "user_id": user["id"],
                "session_id": session_id,
                "messages": new_history,
                "updated_at": now_iso(),
            }
        },
        upsert=True,
    )
    return ChatOut(session_id=session_id, reply=reply)


@router.get("/assistant/history/{session_id}")
async def assistant_history(session_id: str, user: Dict = Depends(get_current_user)):
    sess = await db.chat_sessions.find_one(
        {"user_id": user["id"], "session_id": session_id}, {"_id": 0}
    )
    if not sess:
        return {"session_id": session_id, "messages": []}
    return {"session_id": session_id, "messages": sess["messages"]}


@router.get("/assistant/sessions")
async def assistant_sessions(user: Dict = Depends(get_current_user)):
    items = (
        await db.chat_sessions.find(
            {"user_id": user["id"]},
            {"_id": 0, "session_id": 1, "updated_at": 1, "messages": {"$slice": 1}},
        )
        .sort("updated_at", -1)
        .to_list(50)
    )
    return [
        {
            "session_id": s["session_id"],
            "updated_at": s.get("updated_at"),
            "preview": (s.get("messages", [{}])[0] or {}).get("content", "")[:80],
        }
        for s in items
    ]


# ---------------- Virtual try-on ----------------
TRYON_PROMPT_TEMPLATE = """You are an expert AI fashion virtual try-on system.
Take the PERSON in the first image and visually dress them in the GARMENT shown in the second image.
The garment is: "{garment_name}" — {garment_description}. Primary color: {color}. Category: {category}.

Requirements for the output image:
- Preserve the person's identity, face, skin tone, body proportions, pose, and background EXACTLY.
- Replace ONLY their current upper/lower body clothing with the new garment, matching the garment's actual color, texture, and silhouette.
- Render realistic fabric drape, lighting, shadows, and natural fit on the person's body.
- Output a single high-quality photo-realistic image. Do not add text, watermarks, borders, or collages."""


@router.post("/tryon", response_model=TryOnOut)
async def virtual_tryon(body: TryOnIn, user: Dict = Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(500, "LLM key not configured")
    product = await db.products.find_one({"id": body.product_id}, {"_id": 0})
    if not product:
        raise HTTPException(404, "Product not found")
    if not product.get("images"):
        raise HTTPException(400, "Product has no image")

    user_b64 = body.user_image_base64
    if user_b64.startswith("data:"):
        user_b64 = user_b64.split(",", 1)[1]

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
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY, session_id=session_id, system_message="You are a virtual try-on AI."
    )
    chat.with_model("gemini", "gemini-3.1-flash-image-preview").with_params(
        modalities=["image", "text"]
    )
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


@router.get("/tryon/history")
async def tryon_history(user: Dict = Depends(get_current_user)):
    items = (
        await db.tryon_results.find({"user_id": user["id"]}, {"_id": 0})
        .sort("created_at", -1)
        .limit(20)
        .to_list(20)
    )
    out = []
    for it in items:
        prod = await hydrate_product(it["product_id"])
        out.append(
            {
                "id": it["id"],
                "product": prod.model_dump() if prod else None,
                "result_image_base64": it["result_image_base64"],
                "created_at": it["created_at"],
            }
        )
    return out


# ---------------- Outfit game ----------------
def _outfit_id(item_ids: List[str]) -> str:
    return "-".join(sorted(item_ids))[:64]


@router.get("/outfits/deck", response_model=List[OutfitDeckItem])
async def outfit_deck(count: int = 8, user: Dict = Depends(get_current_user)):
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
        deck.append(
            OutfitDeckItem(
                outfit_id=_outfit_id(ids),
                item_ids=ids,
                items=[Product(**p) for p in picks],
            )
        )
    return deck


@router.post("/outfits/rate")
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
