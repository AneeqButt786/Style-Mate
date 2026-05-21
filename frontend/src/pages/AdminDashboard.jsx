import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { Users, Package, ShoppingBag, DollarSign, ArrowUpRight } from "lucide-react";
import {
    LineChart,
    Line,
    XAxis,
    YAxis,
    Tooltip,
    ResponsiveContainer,
    BarChart,
    Bar,
    PieChart,
    Pie,
    Cell,
} from "recharts";

const COLORS = ["#0A0A0A", "#555555", "#888888", "#DFD7CE", "#2D6A4F"];

const Card = ({ label, value, icon: Icon, link }) => (
    <Link to={link} className="bg-white border border-[#E5E5E5] p-6 hover:-translate-y-0.5 transition" data-testid={`metric-${label.toLowerCase()}`}>
        <div className="flex items-start justify-between mb-3">
            <div className="eyebrow">{label}</div>
            <Icon className="w-4 h-4 text-[#888]" strokeWidth={1.5} />
        </div>
        <div className="font-display text-3xl tracking-tight tabular-nums">{value}</div>
    </Link>
);

export default function AdminDashboard() {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.get("/admin/analytics")
            .then((r) => setData(r.data))
            .finally(() => setLoading(false));
    }, []);

    if (loading) {
        return (
            <div className="max-w-7xl mx-auto px-6 md:px-10 py-12">
                <div className="skeleton h-12 w-1/3 mb-8" />
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    {Array.from({ length: 4 }).map((_, i) => <div key={i} className="skeleton h-28" />)}
                </div>
            </div>
        );
    }
    if (!data) return null;

    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-10 md:py-14" data-testid="admin-dashboard">
            <div className="flex items-end justify-between mb-10">
                <div>
                    <div className="eyebrow mb-2">Admin</div>
                    <h1 className="font-display text-4xl sm:text-5xl tracking-tight">Dashboard</h1>
                </div>
                <div className="hidden md:flex gap-3">
                    <Link to="/admin/products" className="btn-secondary !py-3 !px-5">Products <ArrowUpRight className="w-4 h-4" /></Link>
                    <Link to="/admin/orders" className="btn-secondary !py-3 !px-5">Orders <ArrowUpRight className="w-4 h-4" /></Link>
                    <Link to="/admin/users" className="btn-secondary !py-3 !px-5">Users <ArrowUpRight className="w-4 h-4" /></Link>
                </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10">
                <Card label="Revenue" value={`$${data.totals.revenue.toFixed(0)}`} icon={DollarSign} link="/admin/orders" />
                <Card label="Orders" value={data.totals.orders} icon={ShoppingBag} link="/admin/orders" />
                <Card label="Products" value={data.totals.products} icon={Package} link="/admin/products" />
                <Card label="Users" value={data.totals.users} icon={Users} link="/admin/users" />
            </div>

            <div className="grid lg:grid-cols-3 gap-6 mb-10">
                <div className="lg:col-span-2 bg-white border border-[#E5E5E5] p-6">
                    <div className="eyebrow mb-4">Revenue · last 14 days</div>
                    {data.sales_series.length === 0 ? (
                        <div className="text-[#555] py-12 text-center text-sm">No orders yet.</div>
                    ) : (
                        <ResponsiveContainer width="100%" height={260}>
                            <LineChart data={data.sales_series}>
                                <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} stroke="#888" fontSize={11} />
                                <YAxis stroke="#888" fontSize={11} />
                                <Tooltip contentStyle={{ borderRadius: 0, border: "1px solid #E5E5E5", fontFamily: "Outfit" }} />
                                <Line type="monotone" dataKey="revenue" stroke="#0A0A0A" strokeWidth={2} dot={{ r: 3, fill: "#0A0A0A" }} />
                            </LineChart>
                        </ResponsiveContainer>
                    )}
                </div>
                <div className="bg-white border border-[#E5E5E5] p-6">
                    <div className="eyebrow mb-4">Order status</div>
                    {data.status_counts.length === 0 ? (
                        <div className="text-[#555] py-12 text-center text-sm">No orders.</div>
                    ) : (
                        <ResponsiveContainer width="100%" height={260}>
                            <PieChart>
                                <Pie data={data.status_counts} dataKey="count" nameKey="status" outerRadius={90}>
                                    {data.status_counts.map((entry, idx) => (
                                        <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                                    ))}
                                </Pie>
                                <Tooltip contentStyle={{ borderRadius: 0, border: "1px solid #E5E5E5", fontFamily: "Outfit" }} />
                            </PieChart>
                        </ResponsiveContainer>
                    )}
                </div>
            </div>

            <div className="bg-white border border-[#E5E5E5] p-6">
                <div className="eyebrow mb-4">Top products</div>
                {data.top_products.length === 0 ? (
                    <div className="text-[#555] py-8 text-center text-sm">No sales data yet.</div>
                ) : (
                    <>
                        <ResponsiveContainer width="100%" height={220}>
                            <BarChart data={data.top_products}>
                                <XAxis dataKey="name" stroke="#888" fontSize={10} tickFormatter={(n) => n?.length > 14 ? n.slice(0, 14) + "…" : n} />
                                <YAxis stroke="#888" fontSize={11} />
                                <Tooltip contentStyle={{ borderRadius: 0, border: "1px solid #E5E5E5", fontFamily: "Outfit" }} />
                                <Bar dataKey="qty" fill="#0A0A0A" />
                            </BarChart>
                        </ResponsiveContainer>
                        <div className="mt-6 grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
                            {data.top_products.map((p) => (
                                <div key={p.product_id} className="flex items-center gap-3 bg-[#F8F8F7] p-3">
                                    {p.image && <img src={p.image} alt="" className="w-12 h-14 object-cover" />}
                                    <div className="min-w-0">
                                        <div className="text-xs truncate">{p.name}</div>
                                        <div className="font-mono text-xs text-[#555]">{p.qty} · ${p.revenue.toFixed(0)}</div>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}
