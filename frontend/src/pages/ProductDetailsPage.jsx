import React, { useEffect, useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { Heart, Wand2, ArrowUpRight } from "lucide-react";
import { useCart } from "../context/CartContext";
import { ProductCard } from "../components/ProductCard";
import { ProductReviews } from "../components/ProductReviews";

export default function ProductDetailsPage() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [product, setProduct] = useState(null);
    const [recs, setRecs] = useState([]);
    const [size, setSize] = useState(null);
    const [activeImg, setActiveImg] = useState(0);
    const [loading, setLoading] = useState(true);
    const { addToCart, toggleWishlist, isWishlisted } = useCart();

    useEffect(() => {
        setLoading(true);
        setActiveImg(0);
        Promise.all([
            api.get(`/products/${id}`),
            api.get(`/products/${id}/recommendations`),
        ])
            .then(([p, r]) => {
                setProduct(p.data);
                setSize(p.data.sizes[0]);
                setRecs(r.data);
            })
            .catch(() => setProduct(null))
            .finally(() => setLoading(false));
    }, [id]);

    if (loading) {
        return (
            <div className="max-w-7xl mx-auto px-6 md:px-10 py-16 grid md:grid-cols-2 gap-10">
                <div className="skeleton aspect-[4/5]" />
                <div className="space-y-4">
                    <div className="skeleton h-8 w-2/3" />
                    <div className="skeleton h-6 w-1/3" />
                    <div className="skeleton h-32 w-full" />
                </div>
            </div>
        );
    }
    if (!product) return <div className="max-w-7xl mx-auto p-16 text-center">Product not found</div>;

    const wished = isWishlisted(product.id);

    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-10 md:py-16" data-testid="product-page">
            <div className="text-xs text-[#888] mb-6 tracking-wider uppercase">
                <Link to="/shop" className="hover:text-[#0A0A0A]">Shop</Link>
                <span className="mx-2">/</span>
                <span>{product.category}</span>
            </div>

            <div className="grid md:grid-cols-12 gap-10">
                <div className="md:col-span-7">
                    <div className="bg-[#F8F8F7] aspect-[4/5] overflow-hidden">
                        <img src={product.images[activeImg]} alt={product.name} className="w-full h-full object-cover" />
                    </div>
                    {product.images.length > 1 && (
                        <div className="flex gap-3 mt-4">
                            {product.images.map((img, i) => (
                                <button
                                    key={i}
                                    onClick={() => setActiveImg(i)}
                                    className={`w-20 h-24 overflow-hidden border ${i === activeImg ? "border-[#0A0A0A]" : "border-[#E5E5E5]"}`}
                                    data-testid={`thumb-${i}`}
                                >
                                    <img src={img} alt="" className="w-full h-full object-cover" />
                                </button>
                            ))}
                        </div>
                    )}
                </div>

                <div className="md:col-span-5 md:pl-6">
                    <div className="eyebrow mb-3">{product.brand} · {product.gender}</div>
                    <h1 className="font-display text-3xl md:text-5xl tracking-tight leading-tight">{product.name}</h1>
                    <div className="font-mono text-2xl mt-4 tabular-nums" data-testid="product-price">${product.price.toFixed(2)}</div>

                    <p className="mt-6 text-[#555] leading-relaxed">{product.description}</p>

                    <div className="mt-8">
                        <div className="flex items-center justify-between mb-3">
                            <div className="eyebrow">Size</div>
                            <button className="text-xs text-[#555] hover:text-[#0A0A0A] underline-offset-2 hover:underline">Size guide</button>
                        </div>
                        <div className="flex flex-wrap gap-2">
                            {product.sizes.map((s) => (
                                <button
                                    key={s}
                                    onClick={() => setSize(s)}
                                    className={`min-w-[3.5rem] px-4 py-3 text-xs uppercase tracking-widest border transition ${
                                        size === s
                                            ? "bg-[#0A0A0A] text-white border-[#0A0A0A]"
                                            : "bg-white border-[#E5E5E5] hover:border-[#0A0A0A]"
                                    }`}
                                    data-testid={`size-option-${s}`}
                                >
                                    {s}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="mt-8 flex flex-col sm:flex-row gap-3">
                        <button
                            className="btn-primary flex-1 justify-center"
                            onClick={() => addToCart(product.id, size, 1)}
                            data-testid="add-to-cart-btn"
                        >
                            Add to bag
                        </button>
                        <button
                            className="btn-secondary"
                            onClick={() => toggleWishlist(product.id)}
                            data-testid="pdp-wishlist-btn"
                        >
                            <Heart className="w-4 h-4" strokeWidth={1.5} fill={wished ? "#0A0A0A" : "none"} />
                            {wished ? "Saved" : "Save"}
                        </button>
                    </div>

                    <button
                        className="btn-ai mt-4 w-full justify-center"
                        onClick={() => navigate(`/tryon?product=${product.id}`)}
                        data-testid="tryon-cta-btn"
                    >
                        <Wand2 className="w-4 h-4" strokeWidth={1.8} /> Try on with AI
                    </button>

                    <div className="mt-10 border-t border-[#E5E5E5] pt-6 space-y-3 text-sm text-[#555]">
                        <div className="flex justify-between"><span className="eyebrow">Color</span><span>{product.color}</span></div>
                        <div className="flex justify-between"><span className="eyebrow">Category</span><span>{product.category}</span></div>
                        <div className="flex justify-between"><span className="eyebrow">In stock</span><span>{product.stock}</span></div>
                    </div>
                </div>
            </div>

            {recs.length > 0 && (
                <section className="mt-24 md:mt-32">
                    <div className="flex items-end justify-between mb-10">
                        <div>
                            <div className="eyebrow mb-3">AI suggested</div>
                            <h2 className="font-display text-3xl md:text-4xl tracking-tight">You may also love</h2>
                        </div>
                        <Link to="/shop" className="hidden md:inline-flex items-center gap-2 text-[11px] tracking-[0.16em] uppercase border-b border-[#0A0A0A] pb-0.5">
                            All garments <ArrowUpRight className="w-4 h-4" strokeWidth={1.5} />
                        </Link>
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-x-6 gap-y-12">
                        {recs.map((p, i) => <ProductCard key={p.id} product={p} index={i} />)}
                    </div>
                </section>
            )}

            <ProductReviews productId={product.id} />
        </div>
    );
}
