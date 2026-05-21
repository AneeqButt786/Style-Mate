import React from "react";
import { Link } from "react-router-dom";
import { useCart } from "../context/CartContext";
import { ProductCard } from "../components/ProductCard";
import { ArrowUpRight } from "lucide-react";

export default function WishlistPage() {
    const { wishlist } = useCart();
    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-12 md:py-20" data-testid="wishlist-page">
            <div className="eyebrow mb-3">Saved</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight mb-12">
                {wishlist.length === 0 ? "Begin a wishlist." : "Your wishlist."}
            </h1>
            {wishlist.length === 0 ? (
                <div className="py-12">
                    <p className="text-[#555] mb-8 max-w-md">The pieces you save here help our AI stylist learn your aesthetic.</p>
                    <Link to="/shop" className="btn-primary">Discover pieces <ArrowUpRight className="w-4 h-4" /></Link>
                </div>
            ) : (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-x-6 gap-y-12">
                    {wishlist.map((w, i) => w.product && <ProductCard key={w.id} product={w.product} index={i} />)}
                </div>
            )}
        </div>
    );
}
