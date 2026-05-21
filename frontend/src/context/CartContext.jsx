import React, { createContext, useContext, useState, useCallback, useEffect } from "react";
import { api } from "../lib/api";
import { useAuth } from "./AuthContext";
import { toast } from "sonner";

const CartContext = createContext(null);

export const CartProvider = ({ children }) => {
    const { user } = useAuth();
    const [cart, setCart] = useState([]);
    const [wishlist, setWishlist] = useState([]);
    const [loading, setLoading] = useState(false);

    const refresh = useCallback(async () => {
        if (!user) {
            setCart([]);
            setWishlist([]);
            return;
        }
        setLoading(true);
        try {
            const [c, w] = await Promise.all([api.get("/cart"), api.get("/wishlist")]);
            setCart(c.data);
            setWishlist(w.data);
        } catch (e) {
            // ignore
        } finally {
            setLoading(false);
        }
    }, [user]);

    useEffect(() => {
        refresh();
    }, [refresh]);

    const addToCart = async (product_id, size, qty = 1) => {
        if (!user) {
            toast.error("Please sign in first");
            return false;
        }
        try {
            await api.post("/cart", { product_id, size, qty });
            await refresh();
            toast.success("Added to bag");
            return true;
        } catch (e) {
            toast.error("Could not add to bag");
            return false;
        }
    };

    const removeFromCart = async (item_id) => {
        await api.delete(`/cart/${item_id}`);
        await refresh();
    };

    const toggleWishlist = async (product_id) => {
        if (!user) {
            toast.error("Please sign in first");
            return;
        }
        const existing = wishlist.find((w) => w.product_id === product_id);
        if (existing) {
            await api.delete(`/wishlist/${existing.id}`);
            toast.success("Removed from wishlist");
        } else {
            await api.post("/wishlist", { product_id });
            toast.success("Saved to wishlist");
        }
        await refresh();
    };

    const isWishlisted = (product_id) => wishlist.some((w) => w.product_id === product_id);

    return (
        <CartContext.Provider value={{ cart, wishlist, loading, refresh, addToCart, removeFromCart, toggleWishlist, isWishlisted }}>
            {children}
        </CartContext.Provider>
    );
};

export const useCart = () => useContext(CartContext);
