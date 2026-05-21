import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useCart } from "../context/CartContext";
import { useAuth } from "../context/AuthContext";
import { Trash2, ArrowUpRight, Lock } from "lucide-react";
import { api } from "../lib/api";
import { toast } from "sonner";

export default function CartPage() {
    const { cart, removeFromCart, refresh } = useCart();
    const { user } = useAuth();
    const navigate = useNavigate();
    const [paying, setPaying] = useState(false);
    const [showCheckout, setShowCheckout] = useState(false);
    const [name, setName] = useState(user?.name || "");
    const [address, setAddress] = useState("");

    const subtotal = cart.reduce((a, c) => a + (c.product?.price || 0) * c.qty, 0);

    // On cart mount, release any pending stock reservations from abandoned/cancelled Stripe sessions
    useEffect(() => {
        if (!user) return;
        api.post("/payments/release-pending").catch(() => {});
    }, [user]);

    const startPayment = async () => {
        if (!name || !address) {
            toast.error("Please add your shipping details");
            return;
        }
        setPaying(true);
        try {
            const items = cart.map((c) => ({ product_id: c.product_id, size: c.size, qty: c.qty }));
            const origin = window.location.origin;
            const { data } = await api.post("/payments/checkout", {
                items,
                full_name: name,
                address,
                origin_url: origin,
            });
            window.location.href = data.url;
        } catch (e) {
            toast.error(e?.response?.data?.detail || "Could not start checkout");
            setPaying(false);
        }
    };

    return (
        <div className="max-w-6xl mx-auto px-6 md:px-10 py-12 md:py-20" data-testid="cart-page">
            <div className="eyebrow mb-3">Your Bag</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight mb-10">
                {cart.length === 0 ? "Empty for now." : `${cart.length} piece${cart.length > 1 ? "s" : ""}.`}
            </h1>

            {cart.length === 0 ? (
                <div className="py-12">
                    <p className="text-[#555] mb-8">Begin collecting. Saved pieces feed your AI stylist's recommendations.</p>
                    <Link to="/shop" className="btn-primary">Browse the edit <ArrowUpRight className="w-4 h-4" /></Link>
                </div>
            ) : (
                <div className="grid md:grid-cols-12 gap-10">
                    <div className="md:col-span-8 divide-y divide-[#E5E5E5]">
                        {cart.map((it) => (
                            <div key={it.id} className="flex gap-5 py-6" data-testid={`cart-row-${it.id}`}>
                                <Link to={`/product/${it.product_id}`} className="w-28 h-36 bg-[#F8F8F7] overflow-hidden shrink-0">
                                    {it.product && <img src={it.product.images[0]} alt={it.product.name} className="w-full h-full object-cover" />}
                                </Link>
                                <div className="flex-1 flex flex-col justify-between">
                                    <div>
                                        <div className="eyebrow">{it.product?.brand}</div>
                                        <Link to={`/product/${it.product_id}`} className="font-display text-xl tracking-tight mt-1 block">
                                            {it.product?.name}
                                        </Link>
                                        <div className="text-sm text-[#555] mt-1">Size {it.size} · Qty {it.qty}</div>
                                    </div>
                                    <button
                                        onClick={() => removeFromCart(it.id)}
                                        className="text-xs text-[#555] hover:text-[#D90429] flex items-center gap-1 self-start"
                                        data-testid={`cart-remove-${it.id}`}
                                    >
                                        <Trash2 className="w-3.5 h-3.5" strokeWidth={1.5} /> Remove
                                    </button>
                                </div>
                                <div className="font-mono text-base tabular-nums">${((it.product?.price || 0) * it.qty).toFixed(2)}</div>
                            </div>
                        ))}
                    </div>

                    <aside className="md:col-span-4 bg-[#F8F8F7] p-6 md:p-8 h-fit">
                        <div className="eyebrow mb-4">Order Summary</div>
                        <div className="flex justify-between mb-3 text-sm">
                            <span>Subtotal</span>
                            <span className="font-mono" data-testid="cart-subtotal">${subtotal.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between mb-6 text-sm text-[#555]">
                            <span>Shipping</span>
                            <span>Calculated at next step</span>
                        </div>
                        <div className="hairline mb-6" />
                        <div className="flex justify-between mb-6">
                            <span className="eyebrow">Total</span>
                            <span className="font-mono text-lg" data-testid="cart-total">${subtotal.toFixed(2)}</span>
                        </div>

                        {!showCheckout ? (
                            <button className="btn-primary w-full justify-center" onClick={() => setShowCheckout(true)} data-testid="checkout-btn">
                                Checkout
                            </button>
                        ) : (
                            <div className="space-y-4">
                                <div>
                                    <label className="label-eyebrow">Full Name</label>
                                    <input className="input-line" value={name} onChange={(e) => setName(e.target.value)} data-testid="checkout-name" />
                                </div>
                                <div>
                                    <label className="label-eyebrow">Shipping Address</label>
                                    <textarea
                                        className="input-line resize-none"
                                        rows={3}
                                        value={address}
                                        onChange={(e) => setAddress(e.target.value)}
                                        data-testid="checkout-address"
                                    />
                                </div>
                                <button
                                    className="btn-primary w-full justify-center"
                                    onClick={startPayment}
                                    disabled={paying}
                                    data-testid="pay-stripe-btn"
                                >
                                    <Lock className="w-4 h-4" strokeWidth={1.8} />
                                    {paying ? "Redirecting…" : "Pay with Card"}
                                </button>
                                <div className="text-[10px] uppercase tracking-[0.16em] text-[#888] text-center mt-2">
                                    Secured by Stripe · Visa · Mastercard · Amex
                                </div>
                            </div>
                        )}
                    </aside>
                </div>
            )}
        </div>
    );
}
