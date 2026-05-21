import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import { Plus, Pencil, Trash2, X } from "lucide-react";
import { toast } from "sonner";

const EMPTY = {
    name: "",
    description: "",
    price: 0,
    category: "Tops",
    gender: "Unisex",
    brand: "",
    color: "Black",
    sizes: "S,M,L",
    images: "",
    tags: "",
    stock: 10,
    featured: false,
};

export default function AdminProducts() {
    const [products, setProducts] = useState([]);
    const [loading, setLoading] = useState(true);
    const [editing, setEditing] = useState(null);
    const [form, setForm] = useState(EMPTY);
    const [open, setOpen] = useState(false);

    const refresh = () => {
        setLoading(true);
        api.get("/products", { params: { limit: 500 } })
            .then((r) => setProducts(r.data))
            .finally(() => setLoading(false));
    };

    useEffect(() => {
        refresh();
    }, []);

    const startNew = () => {
        setEditing(null);
        setForm(EMPTY);
        setOpen(true);
    };

    const startEdit = (p) => {
        setEditing(p.id);
        setForm({
            ...p,
            sizes: p.sizes.join(","),
            images: p.images.join("\n"),
            tags: p.tags.join(","),
        });
        setOpen(true);
    };

    const submit = async (e) => {
        e.preventDefault();
        const payload = {
            ...form,
            price: parseFloat(form.price),
            stock: parseInt(form.stock, 10),
            sizes: form.sizes.split(",").map((s) => s.trim()).filter(Boolean),
            images: form.images.split("\n").map((s) => s.trim()).filter(Boolean),
            tags: form.tags.split(",").map((s) => s.trim()).filter(Boolean),
        };
        try {
            if (editing) {
                await api.put(`/admin/products/${editing}`, payload);
                toast.success("Product updated");
            } else {
                await api.post("/admin/products", payload);
                toast.success("Product created");
            }
            setOpen(false);
            refresh();
        } catch (e) {
            toast.error(e?.response?.data?.detail || "Save failed");
        }
    };

    const del = async (id) => {
        if (!confirm("Delete this product? This cannot be undone.")) return;
        try {
            await api.delete(`/admin/products/${id}`);
            toast.success("Deleted");
            refresh();
        } catch (e) {
            toast.error("Delete failed");
        }
    };

    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-10 md:py-14" data-testid="admin-products-page">
            <div className="flex items-end justify-between mb-10">
                <div>
                    <div className="eyebrow mb-2">Admin · Catalog</div>
                    <h1 className="font-display text-4xl sm:text-5xl tracking-tight">Products</h1>
                </div>
                <button onClick={startNew} className="btn-primary" data-testid="admin-new-product-btn">
                    <Plus className="w-4 h-4" /> New product
                </button>
            </div>

            {loading ? (
                <div className="grid gap-3">
                    {Array.from({ length: 5 }).map((_, i) => <div key={i} className="skeleton h-20" />)}
                </div>
            ) : (
                <div className="border-t border-[#E5E5E5]">
                    {products.map((p) => (
                        <div key={p.id} className="flex items-center gap-4 py-4 border-b border-[#E5E5E5]" data-testid={`admin-product-row-${p.id}`}>
                            <div className="w-14 h-16 bg-[#F8F8F7] overflow-hidden shrink-0">
                                {p.images[0] && <img src={p.images[0]} alt="" className="w-full h-full object-cover" />}
                            </div>
                            <div className="flex-1 min-w-0">
                                <div className="font-display text-lg truncate">{p.name}</div>
                                <div className="text-xs text-[#555] truncate">{p.brand} · {p.category} · {p.color} · stock {p.stock}</div>
                            </div>
                            <div className="font-mono text-sm tabular-nums">${p.price.toFixed(0)}</div>
                            <button onClick={() => startEdit(p)} className="text-[#555] hover:text-[#0A0A0A] p-2" data-testid={`admin-edit-${p.id}`}>
                                <Pencil className="w-4 h-4" />
                            </button>
                            <button onClick={() => del(p.id)} className="text-[#555] hover:text-[#D90429] p-2" data-testid={`admin-delete-${p.id}`}>
                                <Trash2 className="w-4 h-4" />
                            </button>
                        </div>
                    ))}
                </div>
            )}

            {open && (
                <div className="fixed inset-0 z-[80] bg-black/40 flex items-center justify-center p-4" onClick={() => setOpen(false)}>
                    <div className="bg-white max-w-2xl w-full max-h-[90vh] overflow-y-auto p-8" onClick={(e) => e.stopPropagation()} data-testid="admin-product-form">
                        <div className="flex items-center justify-between mb-6">
                            <h2 className="font-display text-2xl">{editing ? "Edit product" : "New product"}</h2>
                            <button onClick={() => setOpen(false)}><X className="w-5 h-5" /></button>
                        </div>
                        <form onSubmit={submit} className="grid grid-cols-2 gap-5">
                            <div className="col-span-2">
                                <label className="label-eyebrow">Name</label>
                                <input className="input-line" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} data-testid="form-name" />
                            </div>
                            <div className="col-span-2">
                                <label className="label-eyebrow">Description</label>
                                <textarea className="input-line resize-none" rows={3} required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
                            </div>
                            <div>
                                <label className="label-eyebrow">Price ($)</label>
                                <input className="input-line" type="number" step="0.01" required value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />
                            </div>
                            <div>
                                <label className="label-eyebrow">Stock</label>
                                <input className="input-line" type="number" required value={form.stock} onChange={(e) => setForm({ ...form, stock: e.target.value })} />
                            </div>
                            <div>
                                <label className="label-eyebrow">Category</label>
                                <input className="input-line" required value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
                            </div>
                            <div>
                                <label className="label-eyebrow">Gender</label>
                                <select className="input-line" value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
                                    <option>Unisex</option><option>Women</option><option>Men</option>
                                </select>
                            </div>
                            <div>
                                <label className="label-eyebrow">Brand</label>
                                <input className="input-line" required value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })} />
                            </div>
                            <div>
                                <label className="label-eyebrow">Color</label>
                                <input className="input-line" required value={form.color} onChange={(e) => setForm({ ...form, color: e.target.value })} />
                            </div>
                            <div className="col-span-2">
                                <label className="label-eyebrow">Sizes (comma-separated)</label>
                                <input className="input-line" value={form.sizes} onChange={(e) => setForm({ ...form, sizes: e.target.value })} />
                            </div>
                            <div className="col-span-2">
                                <label className="label-eyebrow">Image URLs (one per line)</label>
                                <textarea className="input-line resize-none" rows={2} value={form.images} onChange={(e) => setForm({ ...form, images: e.target.value })} />
                            </div>
                            <div className="col-span-2">
                                <label className="label-eyebrow">Tags (comma-separated)</label>
                                <input className="input-line" value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} />
                            </div>
                            <div className="col-span-2 flex items-center gap-3">
                                <input id="featured" type="checkbox" checked={form.featured} onChange={(e) => setForm({ ...form, featured: e.target.checked })} />
                                <label htmlFor="featured" className="text-sm">Mark as featured</label>
                            </div>
                            <div className="col-span-2 flex gap-3 pt-4">
                                <button type="submit" className="btn-primary flex-1 justify-center" data-testid="admin-save-product">
                                    {editing ? "Save changes" : "Create product"}
                                </button>
                                <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
