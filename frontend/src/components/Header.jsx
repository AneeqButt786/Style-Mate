import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { ShoppingBag, Heart, User, Menu, X, Search, Sparkles, Wand2, Sun, Moon, LayoutDashboard } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { useTheme } from "../context/ThemeContext";

const navItems = [
    { to: "/shop", label: "Shop" },
    { to: "/tryon", label: "Try-On Studio", ai: true },
    { to: "/assistant", label: "AI Stylist", ai: true },
    { to: "/game", label: "Style Deck", ai: true },
];

export const Header = () => {
    const { user, logout } = useAuth();
    const { cart, wishlist } = useCart();
    const { theme, toggle } = useTheme();
    const [open, setOpen] = useState(false);
    const navigate = useNavigate();

    const cartCount = cart.reduce((a, c) => a + c.qty, 0);
    const isAdmin = user?.role === "admin";

    return (
        <header className="glass-header sticky top-0 z-50" data-testid="site-header">
            <div className="max-w-7xl mx-auto px-6 md:px-10">
                <div className="flex items-center justify-between h-16 md:h-20">
                    <Link to="/" className="flex items-center gap-2" data-testid="logo-link">
                        <span className="font-display text-2xl md:text-[28px] tracking-tight leading-none">
                            StyleMate
                        </span>
                        <span className="hidden md:inline-block w-1.5 h-1.5 bg-[#0A0A0A] rounded-full mt-1" />
                    </Link>

                    <nav className="hidden md:flex items-center gap-10">
                        {navItems.map((it) => (
                            <NavLink
                                key={it.to}
                                to={it.to}
                                data-testid={`nav-${it.label.toLowerCase().replace(/\s+/g, "-")}`}
                                className={({ isActive }) =>
                                    `relative text-[13px] tracking-[0.14em] uppercase font-medium transition-colors flex items-center gap-1.5 ${
                                        isActive ? "text-[#0A0A0A]" : "text-[#555555] hover:text-[#0A0A0A]"
                                    }`
                                }
                            >
                                {it.ai && <Sparkles className="w-3.5 h-3.5" strokeWidth={1.5} />}
                                {it.label}
                            </NavLink>
                        ))}
                        {isAdmin && (
                            <NavLink
                                to="/admin"
                                data-testid="nav-admin"
                                className={({ isActive }) =>
                                    `text-[13px] tracking-[0.14em] uppercase font-medium flex items-center gap-1.5 ${
                                        isActive ? "text-[#0A0A0A]" : "text-[#555555] hover:text-[#0A0A0A]"
                                    }`
                                }
                            >
                                <LayoutDashboard className="w-3.5 h-3.5" strokeWidth={1.5} /> Admin
                            </NavLink>
                        )}
                    </nav>

                    <div className="flex items-center gap-4 md:gap-5">
                        <button
                            onClick={toggle}
                            className="text-[#0A0A0A] hover:opacity-70 transition"
                            data-testid="theme-toggle-btn"
                            aria-label="Toggle theme"
                        >
                            {theme === "dark" ? <Sun className="w-5 h-5" strokeWidth={1.5} /> : <Moon className="w-5 h-5" strokeWidth={1.5} />}
                        </button>
                        <button
                            onClick={() => navigate("/shop")}
                            className="hidden md:block text-[#0A0A0A] hover:opacity-70 transition"
                            data-testid="search-icon-btn"
                            aria-label="Search"
                        >
                            <Search className="w-5 h-5" strokeWidth={1.5} />
                        </button>
                        <Link to="/wishlist" className="relative text-[#0A0A0A] hover:opacity-70" data-testid="wishlist-icon-link">
                            <Heart className="w-5 h-5" strokeWidth={1.5} />
                            {wishlist.length > 0 && (
                                <span className="absolute -top-2 -right-2 bg-[#0A0A0A] text-white text-[10px] w-4 h-4 flex items-center justify-center rounded-full font-mono">
                                    {wishlist.length}
                                </span>
                            )}
                        </Link>
                        <Link to="/cart" className="relative text-[#0A0A0A] hover:opacity-70" data-testid="cart-icon-link">
                            <ShoppingBag className="w-5 h-5" strokeWidth={1.5} />
                            {cartCount > 0 && (
                                <span className="absolute -top-2 -right-2 bg-[#0A0A0A] text-white text-[10px] w-4 h-4 flex items-center justify-center rounded-full font-mono">
                                    {cartCount}
                                </span>
                            )}
                        </Link>
                        {user ? (
                            <div className="hidden md:flex items-center gap-3">
                                <Link to="/profile" className="text-[#0A0A0A] hover:opacity-70" data-testid="profile-link">
                                    <User className="w-5 h-5" strokeWidth={1.5} />
                                </Link>
                                <button
                                    onClick={() => {
                                        logout();
                                        navigate("/");
                                    }}
                                    className="text-[11px] tracking-[0.16em] uppercase text-[#555555] hover:text-[#0A0A0A]"
                                    data-testid="logout-btn"
                                >
                                    Logout
                                </button>
                            </div>
                        ) : (
                            <Link
                                to="/login"
                                className="hidden md:inline-flex text-[11px] tracking-[0.16em] uppercase font-semibold border-b border-[#0A0A0A] pb-0.5 hover:opacity-70"
                                data-testid="login-link"
                            >
                                Sign In
                            </Link>
                        )}
                        <button
                            onClick={() => setOpen(true)}
                            className="md:hidden text-[#0A0A0A]"
                            data-testid="mobile-menu-btn"
                            aria-label="Menu"
                        >
                            <Menu className="w-6 h-6" strokeWidth={1.5} />
                        </button>
                    </div>
                </div>
            </div>

            {open && (
                <div className="fixed inset-0 z-[60] bg-white md:hidden flex flex-col" data-testid="mobile-drawer">
                    <div className="flex items-center justify-between px-6 h-16 border-b border-[#E5E5E5]">
                        <span className="font-display text-2xl">StyleMate</span>
                        <button onClick={() => setOpen(false)} data-testid="close-mobile-menu">
                            <X className="w-6 h-6" strokeWidth={1.5} />
                        </button>
                    </div>
                    <nav className="flex flex-col px-6 py-10 gap-6">
                        {navItems.map((it) => (
                            <Link
                                key={it.to}
                                to={it.to}
                                onClick={() => setOpen(false)}
                                className="text-2xl font-display tracking-tight flex items-center gap-2"
                            >
                                {it.ai && <Wand2 className="w-5 h-5" strokeWidth={1.5} />}
                                {it.label}
                            </Link>
                        ))}
                        {isAdmin && (
                            <Link to="/admin" onClick={() => setOpen(false)} className="text-2xl font-display flex items-center gap-2">
                                <LayoutDashboard className="w-5 h-5" /> Admin
                            </Link>
                        )}
                        <div className="hairline my-6" />
                        {user ? (
                            <>
                                <Link to="/profile" onClick={() => setOpen(false)} className="text-lg">Profile</Link>
                                <button
                                    onClick={() => {
                                        logout();
                                        setOpen(false);
                                        navigate("/");
                                    }}
                                    className="text-lg text-left"
                                >
                                    Logout
                                </button>
                            </>
                        ) : (
                            <>
                                <Link to="/login" onClick={() => setOpen(false)} className="text-lg">Sign in</Link>
                                <Link to="/register" onClick={() => setOpen(false)} className="text-lg">Create account</Link>
                            </>
                        )}
                    </nav>
                </div>
            )}
        </header>
    );
};
