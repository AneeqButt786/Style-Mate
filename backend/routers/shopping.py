"""Cart, wishlist, and direct order endpoints."""
import asyncio
import uuid
from typing import List, Dict

from fastapi import APIRouter, HTTPException, Depends

from db import db
from deps import get_current_user, now_iso, hydrate_product, send_email_safe
from models import (
    CartIn,
    CartItemOut,
    WishlistIn,
    WishlistItemOut,
    OrderIn,
    OrderOut,
)
from email_templates import render_order_confirmation


router = APIRouter()


# ---------------- Cart ----------------
@router.get("/cart", response_model=List[CartItemOut])
async def get_cart(user: Dict = Depends(get_current_user)):
    items = await db.cart.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    out: List[CartItemOut] = []
    for it in items:
        prod = await hydrate_product(it["product_id"])
        out.append(
            CartItemOut(
                id=it["id"],
                product_id=it["product_id"],
                size=it["size"],
                qty=it["qty"],
                product=prod,
            )
        )
    return out


@router.post("/cart", response_model=CartItemOut)
async def add_to_cart(body: CartIn, user: Dict = Depends(get_current_user)):
    existing = await db.cart.find_one(
        {"user_id": user["id"], "product_id": body.product_id, "size": body.size},
        {"_id": 0},
    )
    if existing:
        new_qty = existing["qty"] + body.qty
        await db.cart.update_one({"id": existing["id"]}, {"$set": {"qty": new_qty}})
        prod = await hydrate_product(body.product_id)
        return CartItemOut(
            id=existing["id"],
            product_id=body.product_id,
            size=body.size,
            qty=new_qty,
            product=prod,
        )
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
    return CartItemOut(
        id=item["id"],
        product_id=item["product_id"],
        size=item["size"],
        qty=item["qty"],
        product=prod,
    )


@router.delete("/cart/{item_id}")
async def remove_cart(item_id: str, user: Dict = Depends(get_current_user)):
    r = await db.cart.delete_one({"id": item_id, "user_id": user["id"]})
    if r.deleted_count == 0:
        raise HTTPException(404, "Cart item not found")
    return {"ok": True}


# ---------------- Wishlist ----------------
@router.get("/wishlist", response_model=List[WishlistItemOut])
async def get_wishlist(user: Dict = Depends(get_current_user)):
    items = await db.wishlist.find({"user_id": user["id"]}, {"_id": 0}).to_list(200)
    out = []
    for it in items:
        prod = await hydrate_product(it["product_id"])
        out.append(WishlistItemOut(id=it["id"], product_id=it["product_id"], product=prod))
    return out


@router.post("/wishlist", response_model=WishlistItemOut)
async def add_wishlist(body: WishlistIn, user: Dict = Depends(get_current_user)):
    existing = await db.wishlist.find_one(
        {"user_id": user["id"], "product_id": body.product_id}, {"_id": 0}
    )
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


@router.delete("/wishlist/{item_id}")
async def remove_wishlist(item_id: str, user: Dict = Depends(get_current_user)):
    r = await db.wishlist.delete_one({"id": item_id, "user_id": user["id"]})
    if r.deleted_count == 0:
        raise HTTPException(404, "Wishlist item not found")
    return {"ok": True}


# ---------------- Direct orders (legacy / admin) ----------------
@router.post("/orders", response_model=OrderOut)
async def create_order(body: OrderIn, user: Dict = Depends(get_current_user)):
    """Direct order creation (no Stripe). Used by tests and admin flows.
    Decrements stock atomically and rejects if insufficient.
    """
    if not body.items:
        raise HTTPException(400, "Empty order")
    enriched_items = []
    total = 0.0
    reserved: List = []  # (pid, qty) to refund on failure

    try:
        for it in body.items:
            r = await db.products.update_one(
                {"id": it.product_id, "stock": {"$gte": it.qty}},
                {"$inc": {"stock": -it.qty}},
            )
            if r.matched_count == 0:
                # check why
                prod = await db.products.find_one({"id": it.product_id}, {"_id": 0})
                if not prod:
                    raise HTTPException(400, f"Product {it.product_id} not found")
                raise HTTPException(
                    400,
                    f"Insufficient stock for {prod['name']} (only {prod.get('stock', 0)} left)",
                )
            reserved.append((it.product_id, it.qty))

            prod = await db.products.find_one({"id": it.product_id}, {"_id": 0})
            enriched_items.append(
                {
                    "product_id": prod["id"],
                    "name": prod["name"],
                    "image": prod["images"][0] if prod["images"] else "",
                    "price": prod["price"],
                    "size": it.size,
                    "qty": it.qty,
                }
            )
            total += prod["price"] * it.qty
    except HTTPException:
        # Roll back any reserved stock
        for pid, qty in reserved:
            await db.products.update_one({"id": pid}, {"$inc": {"stock": qty}})
        raise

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
    await db.cart.delete_many({"user_id": user["id"]})
    html = render_order_confirmation(order, user)
    asyncio.create_task(
        send_email_safe(user["email"], f"Order confirmed · #{order['id'][:8]}", html)
    )
    return OrderOut(
        id=order["id"],
        items=order["items"],
        total=order["total"],
        status=order["status"],
        address=order["address"],
        full_name=order["full_name"],
        created_at=order["created_at"],
    )


@router.get("/orders", response_model=List[OrderOut])
async def list_orders(user: Dict = Depends(get_current_user)):
    items = (
        await db.orders.find({"user_id": user["id"]}, {"_id": 0})
        .sort("created_at", -1)
        .to_list(100)
    )
    return [
        OrderOut(
            id=i["id"],
            items=i["items"],
            total=i["total"],
            status=i["status"],
            address=i["address"],
            full_name=i["full_name"],
            created_at=i["created_at"],
        )
        for i in items
    ]
