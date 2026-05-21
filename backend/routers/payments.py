"""Stripe payments — checkout, status polling (with cached fallback), webhook,
plus atomic stock reservation at checkout and release-pending support."""
import asyncio
import uuid
from typing import Dict, Optional

from fastapi import APIRouter, HTTPException, Depends, Request

from emergentintegrations.payments.stripe.checkout import (
    StripeCheckout,
    CheckoutSessionRequest,
)

from config import STRIPE_API_KEY
from db import db
from deps import get_current_user, now_iso, send_email_safe, log
from models import (
    PaymentCheckoutIn,
    PaymentCheckoutOut,
    PaymentStatusOut,
)
from email_templates import render_order_confirmation


router = APIRouter()


# ---------------- Stock helpers ----------------
async def _reserve_stock(items_snapshot):
    """Atomically decrement stock for each item. Returns list of (pid, qty) reserved.
    Raises HTTPException 400 on insufficient stock — caller is expected to roll back."""
    reserved = []
    try:
        for it in items_snapshot:
            r = await db.products.update_one(
                {"id": it["product_id"], "stock": {"$gte": it["qty"]}},
                {"$inc": {"stock": -it["qty"]}},
            )
            if r.matched_count == 0:
                raise HTTPException(400, f"Insufficient stock for {it['name']}")
            reserved.append((it["product_id"], it["qty"]))
    except HTTPException:
        for pid, qty in reserved:
            await db.products.update_one({"id": pid}, {"$inc": {"stock": qty}})
        raise
    return reserved


async def _restore_stock_for_session(session_id: str) -> bool:
    """Refund reserved stock for a pending session. Idempotent."""
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not tx:
        return False
    if tx.get("order_id") or tx.get("stock_released"):
        return False
    for it in tx.get("items_snapshot", []):
        await db.products.update_one({"id": it["product_id"]}, {"$inc": {"stock": it["qty"]}})
    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"stock_released": True, "status": "released", "released_at": now_iso()}},
    )
    return True


# ---------------- Finalize after payment ----------------
async def _finalize_paid_session(session_id: str) -> Optional[str]:
    """Idempotently create an order from a paid payment_transactions record.
    Stock is NOT decremented here — it was reserved at /payments/checkout."""
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not tx:
        return None
    if tx.get("order_id"):
        return tx["order_id"]
    if tx.get("payment_status") != "paid":
        return None
    if tx.get("stock_released"):
        # Stock was released — cannot fulfill silently. Mark and skip.
        log.warning(f"Paid session {session_id[:20]} has released stock — skipping order creation")
        return None

    user = await db.users.find_one({"id": tx["user_id"]}, {"_id": 0})
    if not user:
        return None

    order = {
        "id": str(uuid.uuid4()),
        "user_id": tx["user_id"],
        "items": tx["items_snapshot"],
        "total": round(tx["amount"], 2),
        "status": "confirmed",
        "address": tx.get("address", ""),
        "full_name": tx.get("full_name", ""),
        "created_at": now_iso(),
        "payment_session_id": session_id,
    }
    await db.orders.insert_one(dict(order))
    await db.cart.delete_many({"user_id": tx["user_id"]})
    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"order_id": order["id"], "status": "completed", "completed_at": now_iso()}},
    )
    html = render_order_confirmation(order, user)
    asyncio.create_task(
        send_email_safe(user["email"], f"Order confirmed · #{order['id'][:8]}", html)
    )
    return order["id"]


# ---------------- Endpoints ----------------
@router.post("/payments/checkout", response_model=PaymentCheckoutOut)
async def payments_checkout(body: PaymentCheckoutIn, user: Dict = Depends(get_current_user)):
    if not STRIPE_API_KEY:
        raise HTTPException(500, "Stripe not configured")
    if not body.items:
        raise HTTPException(400, "Empty cart")

    # Server-side enrichment + price calc (never trust frontend amounts)
    enriched_items = []
    total = 0.0
    for it in body.items:
        prod = await db.products.find_one({"id": it.product_id}, {"_id": 0})
        if not prod:
            raise HTTPException(400, f"Product {it.product_id} not found")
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

    # Atomically reserve stock so concurrent checkouts don't overcommit
    await _reserve_stock(enriched_items)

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
        # Roll back reserved stock on Stripe failure
        for it in enriched_items:
            await db.products.update_one({"id": it["product_id"]}, {"$inc": {"stock": it["qty"]}})
        log.exception("stripe create session failed")
        raise HTTPException(502, f"Stripe error: {str(e)[:160]}")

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
        "stock_released": False,
        "created_at": now_iso(),
    })

    return PaymentCheckoutOut(url=session.url, session_id=session.session_id)


@router.get("/payments/status/{session_id}", response_model=PaymentStatusOut)
async def payments_status(session_id: str, user: Dict = Depends(get_current_user)):
    if not STRIPE_API_KEY:
        raise HTTPException(500, "Stripe not configured")
    tx = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not tx:
        raise HTTPException(404, "Payment session not found")
    if tx["user_id"] != user["id"]:
        raise HTTPException(403, "Not your payment session")

    stripe = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
    try:
        status_obj = await stripe.get_checkout_status(session_id)
    except Exception as e:
        # Emergent Stripe gateway may 404 immediately after creation. Fall back to cache.
        log.warning(f"stripe status retrieve failed for {session_id[:20]}: {e}")
        return PaymentStatusOut(
            status=tx.get("checkout_status") or "open",
            payment_status=tx.get("payment_status") or "pending",
            amount_total=float(tx.get("amount", 0)),
            currency=tx.get("currency", "usd"),
            order_id=tx.get("order_id"),
        )

    await db.payment_transactions.update_one(
        {"session_id": session_id},
        {"$set": {"payment_status": status_obj.payment_status, "checkout_status": status_obj.status}},
    )

    order_id = tx.get("order_id")
    if status_obj.payment_status == "paid" and not order_id:
        order_id = await _finalize_paid_session(session_id)
    elif status_obj.status == "expired" and not order_id and not tx.get("stock_released"):
        # Refund the reservation
        await _restore_stock_for_session(session_id)

    return PaymentStatusOut(
        status=status_obj.status,
        payment_status=status_obj.payment_status,
        amount_total=(status_obj.amount_total or 0) / 100.0,
        currency=status_obj.currency or "usd",
        order_id=order_id,
    )


@router.post("/payments/release-pending")
async def release_pending(user: Dict = Depends(get_current_user)):
    """Release reserved stock for the current user's pending (unpaid, un-released) sessions.
    Called from the cart page when the user returns from a cancelled Stripe redirect."""
    pendings = await db.payment_transactions.find(
        {
            "user_id": user["id"],
            "order_id": None,
            "stock_released": False,
            "payment_status": {"$ne": "paid"},
        },
        {"_id": 0, "session_id": 1},
    ).to_list(20)
    released = 0
    for tx in pendings:
        ok = await _restore_stock_for_session(tx["session_id"])
        if ok:
            released += 1
    return {"released": released}


@router.post("/webhook/stripe")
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
    if evt.event_type == "checkout.session.completed" and evt.payment_status == "paid":
        await _finalize_paid_session(evt.session_id)
    elif evt.event_type in ("checkout.session.expired", "checkout.session.async_payment_failed"):
        await _restore_stock_for_session(evt.session_id)
    return {"received": True}
