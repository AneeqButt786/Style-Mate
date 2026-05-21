import React from "react";
import { Link } from "react-router-dom";
import { Heart } from "lucide-react";
import { useCart } from "../context/CartContext";

export const ProductCard = ({ product, index = 0 }) => {
    const { toggleWishlist, isWishlisted } = useCart();
    const wished = isWishlisted(product.id);

    return (
        <Link
            to={`/product/${product.id}`}
            className="product-card block group sm-fade-up"
            style={{ animationDelay: `${index * 60}ms` }}
            data-testid={`product-card-${product.id}`}
        >
            <div className="relative overflow-hidden bg-[#F8F8F7] aspect-[3/4]">
                <img
                    src={product.images[0]}
                    alt={product.name}
                    className="product-img w-full h-full object-cover"
                    loading="lazy"
                />
                <button
                    onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        toggleWishlist(product.id);
                    }}
                    className="absolute top-4 right-4 bg-white/85 backdrop-blur w-9 h-9 flex items-center justify-center hover:bg-white transition"
                    aria-label="Wishlist"
                    data-testid={`wishlist-toggle-${product.id}`}
                >
                    <Heart
                        className="w-4 h-4"
                        strokeWidth={1.5}
                        fill={wished ? "#0A0A0A" : "none"}
                        color="#0A0A0A"
                    />
                </button>
                {product.featured && (
                    <span className="absolute top-4 left-4 bg-[#DFD7CE] text-[#0A0A0A] text-[10px] tracking-[0.18em] uppercase px-3 py-1 font-semibold">
                        Featured
                    </span>
                )}
            </div>
            <div className="pt-4 pb-2 flex items-start justify-between gap-3">
                <div>
                    <div className="text-[11px] uppercase tracking-[0.14em] text-[#888]">{product.brand}</div>
                    <div className="font-display text-lg leading-tight tracking-tight mt-1">{product.name}</div>
                </div>
                <div className="font-mono text-sm tabular-nums whitespace-nowrap mt-1">${product.price.toFixed(0)}</div>
            </div>
        </Link>
    );
};
