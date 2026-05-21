"""Admin endpoints: products CRUD, users, orders, analytics, trends."""
import asyncio
import uuid
from collections import Counter, defaultdict
from typing import Dict

from fastapi import APIRouter, HTTPException, Depends

from db import db
from deps import get_admin_user, now_iso, send_email_safe
from models import (
    AdminProductIn,
    OrderStatusIn,
    UserRoleIn,
    Product,
    VALID_ORDER_STATUSES,
)
from email_templates import render_status_update


router = APIRouter()


# ---------------- Products ----------------
@router.post("/admin/products", response_model=Product)
async def admin_create_product(body: AdminProductIn, _: Dict = Depends(get_admin_user)):
    doc = body.model_dump()
    doc["id"] = str(uuid.uuid4())
    doc["created_at"] = now_iso()
    await db.products.insert_one(dict(doc))
    return Product(**doc)


@router.put("/admin/products/{product_id}", response_model=Product)
async def admin_update_product(product_id: str, body: AdminProductIn, _: Dict = Depends(get_admin_user)):
    doc = body.model_dump()
    r = await db.products.update_one({"id": product_id}, {"$set": doc})
    if r.matched_count == 0:
        raise HTTPException(404, "Product not found")
    updated = await db.products.find_one({"id": product_id}, {"_id": 0})
    return Product(**updated)


@router.delete("/admin/products/{product_id}")
async def admin_delete_product(product_id: str, _: Dict = Depends(get_admin_user)):
    r = await db.products.delete_one({"id": product_id})
    if r.deleted_count == 0:
        raise HTTPException(404, "Product not found")
    await db.cart.delete_many({"product_id": product_id})
    await db.wishlist.delete_many({"product_id": product_id})
    await db.reviews.delete_many({"product_id": product_id})
    return {"ok": True}


# ---------------- Users ----------------
@router.get("/admin/users")
async def admin_list_users(_: Dict = Depends(get_admin_user)):
    items = await db.users.find({}, {"_id": 0, "password_hash": 0}).to_list(500)
    return items


@router.patch("/admin/users/{user_id}")
async def admin_update_user_role(
    user_id: str, body: UserRoleIn, admin: Dict = Depends(get_admin_user)
):
    if body.role not in ("admin", "user"):
        raise HTTPException(400, "role must be 'admin' or 'user'")
    if user_id == admin["id"] and body.role != "admin":
        raise HTTPException(400, "You cannot remove your own admin role")
    r = await db.users.update_one({"id": user_id}, {"$set": {"role": body.role}})
    if r.matched_count == 0:
        raise HTTPException(404, "User not found")
    return {"ok": True, "role": body.role}


@router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, admin: Dict = Depends(get_admin_user)):
    if user_id == admin["id"]:
        raise HTTPException(400, "You cannot delete yourself")
    target = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not target:
        raise HTTPException(404, "User not found")
    await db.users.delete_one({"id": user_id})
    await db.cart.delete_many({"user_id": user_id})
    await db.wishlist.delete_many({"user_id": user_id})
    await db.outfit_ratings.delete_many({"user_id": user_id})
    await db.chat_sessions.delete_many({"user_id": user_id})
    return {"ok": True}


# ---------------- Orders ----------------
@router.get("/admin/orders")
async def admin_list_orders(_: Dict = Depends(get_admin_user)):
    items = await db.orders.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    user_ids = list({i["user_id"] for i in items})
    users_map = {}
    if user_ids:
        users = await db.users.find(
            {"id": {"$in": user_ids}}, {"_id": 0, "id": 1, "name": 1, "email": 1}
        ).to_list(500)
        users_map = {u["id"]: u for u in users}
    for i in items:
        u = users_map.get(i["user_id"])
        i["user_name"] = u["name"] if u else "—"
        i["user_email"] = u["email"] if u else "—"
    return items


@router.patch("/admin/orders/{order_id}/status")
async def admin_update_order_status(
    order_id: str, body: OrderStatusIn, _: Dict = Depends(get_admin_user)
):
    if body.status not in VALID_ORDER_STATUSES:
        raise HTTPException(400, f"Invalid status. Must be one of: {sorted(VALID_ORDER_STATUSES)}")
    order = await db.orders.find_one({"id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if order["status"] == body.status:
        return {"ok": True, "status": body.status, "unchanged": True}
    await db.orders.update_one({"id": order_id}, {"$set": {"status": body.status}})
    customer = await db.users.find_one({"id": order["user_id"]}, {"_id": 0})
    if customer and customer.get("email"):
        order["status"] = body.status
        html = render_status_update(order, customer)
        asyncio.create_task(
            send_email_safe(customer["email"], f"Order #{order_id[:8]} is now {body.status}", html)
        )
    return {"ok": True, "status": body.status}


# ---------------- Analytics ----------------
@router.get("/admin/analytics")
async def admin_analytics(_: Dict = Depends(get_admin_user)):
    total_users = await db.users.count_documents({})
    total_products = await db.products.count_documents({})
    total_orders = await db.orders.count_documents({})
    orders = await db.orders.find({}, {"_id": 0}).to_list(2000)
    total_revenue = round(sum(o["total"] for o in orders), 2)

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

    # Always include all 5 valid statuses (even with count 0)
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


# ---------------- Trends (game-driven) ----------------
@router.get("/admin/trends")
async def admin_trends(_: Dict = Depends(get_admin_user)):
    ratings = await db.outfit_ratings.find({}, {"_id": 0}).to_list(5000)

    # Batch-load every referenced product in ONE Mongo round-trip
    all_item_ids: set = set()
    for r in ratings:
        if r["action"] == "love":
            all_item_ids.update(r["item_ids"])
    products_by_id: Dict[str, dict] = {}
    if all_item_ids:
        prods = await db.products.find(
            {"id": {"$in": list(all_item_ids)}}, {"_id": 0}
        ).to_list(500)
        products_by_id = {p["id"]: p for p in prods}

    love_tags: Counter = Counter()
    love_colors: Counter = Counter()
    love_cats: Counter = Counter()
    love_count = 0
    pass_count = 0
    for r in ratings:
        if r["action"] == "pass":
            pass_count += 1
            continue
        love_count += 1
        for pid in r["item_ids"]:
            it = products_by_id.get(pid)
            if not it:
                continue
            for t in it["tags"]:
                love_tags[t] += 1
            love_colors[it["color"]] += 1
            love_cats[it["category"]] += 1

    total = love_count + pass_count
    return {
        "totals": {"loves": love_count, "passes": pass_count, "ratings": total},
        "love_rate": round((love_count / total) * 100, 1) if total else 0.0,
        "top_tags": [{"tag": t, "count": c} for t, c in love_tags.most_common(10)],
        "top_colors": [{"color": c, "count": n} for c, n in love_colors.most_common(8)],
        "top_categories": [{"category": c, "count": n} for c, n in love_cats.most_common(8)],
    }
