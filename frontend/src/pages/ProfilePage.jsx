import React, { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Link } from "react-router-dom";

export default function ProfilePage() {
    const { user, logout } = useAuth();
    const [orders, setOrders] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.get("/orders").then((r) => setOrders(r.data)).finally(() => setLoading(false));
    }, []);

    if (!user) return null;

    return (
        <div className="max-w-5xl mx-auto px-6 md:px-10 py-12 md:py-16" data-testid="profile-page">
            <div className="eyebrow mb-3">Wardrobe</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight">Welcome back, {user.name.split(" ")[0]}.</h1>
            <p className="text-[#555] mt-3">{user.email}</p>

            <div className="mt-10 grid md:grid-cols-3 gap-6">
                <div className="bg-[#F8F8F7] p-6">
                    <div className="eyebrow mb-2">Orders</div>
                    <div className="font-display text-3xl">{orders.length}</div>
                </div>
                <div className="bg-[#F8F8F7] p-6">
                    <div className="eyebrow mb-2">Lifetime spend</div>
                    <div className="font-display text-3xl font-mono">${orders.reduce((a, o) => a + o.total, 0).toFixed(0)}</div>
                </div>
                <div className="bg-[#0A0A0A] text-white p-6 flex flex-col justify-between">
                    <div>
                        <div className="eyebrow !text-white/60 mb-2">Try a new look</div>
                        <div className="font-display text-2xl leading-tight">Open AI Studio</div>
                    </div>
                    <Link to="/tryon" className="text-xs uppercase tracking-[0.16em] border-b border-white pb-0.5 self-start mt-4">Open →</Link>
                </div>
            </div>

            <section className="mt-16">
                <h2 className="font-display text-2xl mb-6 tracking-tight">Order history</h2>
                {loading ? (
                    <div className="skeleton h-24" />
                ) : orders.length === 0 ? (
                    <div className="text-[#555]">No orders yet. <Link to="/shop" className="underline">Begin browsing</Link>.</div>
                ) : (
                    <div className="divide-y divide-[#E5E5E5] border-t border-b border-[#E5E5E5]">
                        {orders.map((o) => (
                            <div key={o.id} className="py-5 flex items-center gap-5" data-testid={`order-row-${o.id}`}>
                                <div className="flex -space-x-3">
                                    {o.items.slice(0, 3).map((it, i) => (
                                        <div key={i} className="w-14 h-14 bg-[#F8F8F7] overflow-hidden border-2 border-white">
                                            <img src={it.image} alt={it.name} className="w-full h-full object-cover" />
                                        </div>
                                    ))}
                                </div>
                                <div className="flex-1">
                                    <div className="eyebrow">Order #{o.id.slice(0, 6)}</div>
                                    <div className="text-sm mt-1">{o.items.length} piece{o.items.length > 1 ? "s" : ""} · {new Date(o.created_at).toLocaleDateString()}</div>
                                </div>
                                <div className="font-mono">${o.total.toFixed(2)}</div>
                                <div className="text-xs uppercase tracking-[0.16em] text-[#2D6A4F]">{o.status}</div>
                            </div>
                        ))}
                    </div>
                )}
            </section>

            <button onClick={logout} className="mt-12 text-xs text-[#555] underline underline-offset-2" data-testid="profile-logout-btn">
                Sign out
            </button>
        </div>
    );
}
