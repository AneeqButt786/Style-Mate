import React from "react";
import { Link } from "react-router-dom";

export const Footer = () => {
    return (
        <footer className="border-t border-[#E5E5E5] mt-20" data-testid="site-footer">
            <div className="max-w-7xl mx-auto px-6 md:px-10 py-16 md:py-20 grid grid-cols-2 md:grid-cols-4 gap-10">
                <div className="col-span-2">
                    <div className="font-display text-3xl tracking-tight mb-3">StyleMate</div>
                    <p className="text-[#555] text-sm leading-relaxed max-w-sm">
                        AI-enhanced fashion. Curated garments, personalised styling, and realistic virtual try-on — for a future-forward wardrobe.
                    </p>
                </div>
                <div>
                    <div className="eyebrow mb-4">Shop</div>
                    <ul className="space-y-2 text-sm text-[#555]">
                        <li><Link to="/shop" className="hover:text-[#0A0A0A]">All Garments</Link></li>
                        <li><Link to="/shop?category=Outerwear" className="hover:text-[#0A0A0A]">Outerwear</Link></li>
                        <li><Link to="/shop?category=Knitwear" className="hover:text-[#0A0A0A]">Knitwear</Link></li>
                        <li><Link to="/shop?category=Dresses" className="hover:text-[#0A0A0A]">Dresses</Link></li>
                    </ul>
                </div>
                <div>
                    <div className="eyebrow mb-4">Experience</div>
                    <ul className="space-y-2 text-sm text-[#555]">
                        <li><Link to="/tryon" className="hover:text-[#0A0A0A]">Virtual Try-On</Link></li>
                        <li><Link to="/assistant" className="hover:text-[#0A0A0A]">AI Stylist</Link></li>
                        <li><Link to="/profile" className="hover:text-[#0A0A0A]">Your Wardrobe</Link></li>
                    </ul>
                </div>
            </div>
            <div className="border-t border-[#E5E5E5]">
                <div className="max-w-7xl mx-auto px-6 md:px-10 py-6 flex flex-col md:flex-row justify-between gap-3 text-xs text-[#888] tracking-wider uppercase">
                    <div>© {new Date().getFullYear()} StyleMate. All rights reserved.</div>
                    <div className="font-mono">Crafted with intention.</div>
                </div>
            </div>
        </footer>
    );
};
