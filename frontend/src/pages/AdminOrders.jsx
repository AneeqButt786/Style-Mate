import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import { toast } from "sonner";

const STATUSES = ["confirmed", "processing", "shipped", "delivered", "cancelled"];
const STATUS_COLOR = {
    confirmed: "#0A0A0A",
    processing: "#F4A261",
    shipped: "#1d4ed8",
    delivered: "#2D6A4F",
    cancelled: "#D90429",
};

export default function AdminOrders() {
    const [orders, setOrders] = useState([]);
    const [loading, setLoading] = useState(true);

    const refresh = () => {
        setLoading(true);
        api.get("/admin/orders")
            .then((r) => setOrders(r.data))
            .finally(() => setLoading(false));
    };

    useEffect(() => {
        refresh();
    }, []);

    const updateStatus = async (id, status) => {
        try {
            await api.patch(`/admin/orders/${id}/status`, { status });
            toast.success(`Order ${status}`);
            setOrders((cur) => cur.map((o) => o.id === id ? { ...o, status } : o));
        } catch (e) {
            toast.error("Could not update status");
        }
    };

    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-10 md:py-14" data-testid="admin-orders-page">
            <div className="eyebrow mb-2">Admin · Fulfilment</div>
            <h1 className="font-display text-4xl sm:text-5xl tracking-tight mb-10">Orders</h1>

            {loading ? (
                <div className="grid gap-3">
                    {Array.from({ length: 5 }).map((_, i) => <div key={i} className="skeleton h-20" />)}
                </div>
            ) : orders.length === 0 ? (
                <div className="text-[#555] py-12">No orders yet.</div>
            ) : (
                <div className="border-t border-[#E5E5E5]">
                    {orders.map((o) => (
                        <div key={o.id} className="grid grid-cols-12 gap-4 items-center py-5 border-b border-[#E5E5E5]" data-testid={`admin-order-row-${o.id}`}>
                            <div className="col-span-3">
                                <div className="eyebrow">#{o.id.slice(0, 8)}</div>
                                <div className="text-xs text-[#555] mt-1">{new Date(o.created_at).toLocaleString()}</div>
                            </div>
                            <div className="col-span-3">
                                <div className="text-sm font-medium">{o.user_name}</div>
                                <div className="text-xs text-[#555]">{o.user_email}</div>
                            </div>
                            <div className="col-span-2 flex -space-x-2">
                                {o.items.slice(0, 4).map((it, i) => (
                                    <div key={i} className="w-10 h-12 bg-[#F8F8F7] overflow-hidden border-2 border-white">
                                        {it.image && <img src={it.image} alt="" className="w-full h-full object-cover" />}
                                    </div>
                                ))}
                            </div>
                            <div className="col-span-1 font-mono text-sm tabular-nums">${o.total.toFixed(0)}</div>
                            <div className="col-span-3 flex items-center gap-2 justify-end">
                                <span className="inline-block w-2 h-2 rounded-full" style={{ background: STATUS_COLOR[o.status] || "#888" }} />
                                <select
                                    value={o.status}
                                    onChange={(e) => updateStatus(o.id, e.target.value)}
                                    className="text-xs uppercase tracking-[0.16em] bg-transparent border border-[#E5E5E5] py-2 px-3 cursor-pointer"
                                    data-testid={`admin-order-status-${o.id}`}
                                >
                                    {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                                </select>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
