import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, Sparkles, Wand2, MessageSquare } from "lucide-react";
import { api } from "../lib/api";
import { ProductCard } from "../components/ProductCard";
import { ProductSkeleton } from "../components/ProductSkeleton";

const HERO_IMG = "https://static.prod-images.emergentagent.com/jobs/2d0952f9-d3d9-46e2-bbc5-684d8d5ebc31/images/884509a3ed95759179ab19690a5fcde5117c1cd8b2c0a85e1aad06832ba07360.png";
const TRYON_IMG = "https://static.prod-images.emergentagent.com/jobs/2d0952f9-d3d9-46e2-bbc5-684d8d5ebc31/images/1a89898e7b2ec29ca693cb40f0dfa5e6c3852bf7eb9e66c99faa2453f7e890e3.png";

const Marquee = () => {
    const items = ["Crafted in Italy", "AI-Tuned Fit", "Carbon-Neutral Shipping", "Trial Try-On", "Hand-Finished Pieces", "Studio Direct"];
    const all = [...items, ...items];
    return (
        <div className="border-y border-[#E5E5E5] py-4 overflow-hidden bg-white">
            <div className="marquee-track flex gap-12 whitespace-nowrap text-[#0A0A0A] eyebrow">
                {all.map((t, i) => (
                    <span key={i} className="flex items-center gap-12">
                        {t}
                        <span className="w-1 h-1 bg-[#0A0A0A] rounded-full" />
                    </span>
                ))}
            </div>
        </div>
    );
};

export default function HomePage() {
    const [featured, setFeatured] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.get("/products", { params: { featured: true, limit: 8 } })
            .then((r) => setFeatured(r.data))
            .finally(() => setLoading(false));
    }, []);

    return (
        <div data-testid="home-page">
            {/* Hero */}
            <section className="relative overflow-hidden">
                <div className="max-w-7xl mx-auto px-6 md:px-10 pt-12 md:pt-20 pb-16 md:pb-28 grid md:grid-cols-12 gap-10 items-center">
                    <div className="md:col-span-6 sm-fade-up">
                        <div className="eyebrow mb-6 flex items-center gap-2">
                            <Sparkles className="w-3.5 h-3.5" strokeWidth={1.5} />
                            New season · AI Stylist live
                        </div>
                        <h1 className="font-display text-5xl sm:text-6xl lg:text-7xl tracking-tight leading-[0.95]">
                            Wear what <em className="not-italic underline decoration-[#DFD7CE] decoration-[6px] underline-offset-[10px]">looks back</em> at you.
                        </h1>
                        <p className="mt-7 text-[#555] text-base md:text-lg leading-relaxed max-w-md">
                            A boutique tuned by intelligence. Discover garments, see them on you, and let your AI stylist compose your next look.
                        </p>
                        <div className="mt-10 flex flex-wrap gap-4">
                            <Link to="/shop" className="btn-primary" data-testid="hero-shop-btn">
                                Browse Collection <ArrowUpRight className="w-4 h-4" strokeWidth={1.8} />
                            </Link>
                            <Link to="/tryon" className="btn-ai" data-testid="hero-tryon-btn">
                                <Wand2 className="w-4 h-4" strokeWidth={1.8} /> Try-On Studio
                            </Link>
                        </div>
                    </div>
                    <div className="md:col-span-6 relative">
                        <div className="relative aspect-[4/5] overflow-hidden bg-[#F8F8F7]">
                            <img src={HERO_IMG} alt="StyleMate season" className="w-full h-full object-cover" />
                            <div className="absolute bottom-6 left-6 right-6 bg-white/85 backdrop-blur p-5 flex items-center justify-between">
                                <div>
                                    <div className="eyebrow">Look 014</div>
                                    <div className="font-display text-xl tracking-tight">Quiet Architecture</div>
                                </div>
                                <Link to="/shop" className="text-[11px] tracking-[0.16em] uppercase border-b border-[#0A0A0A] pb-0.5">Shop</Link>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <Marquee />

            {/* Featured */}
            <section className="max-w-7xl mx-auto px-6 md:px-10 py-20 md:py-28">
                <div className="flex items-end justify-between mb-10 md:mb-14">
                    <div>
                        <div className="eyebrow mb-3">Curated · Season 04</div>
                        <h2 className="font-display text-3xl sm:text-4xl lg:text-5xl tracking-tight leading-tight">Pieces our AI keeps recommending.</h2>
                    </div>
                    <Link to="/shop" className="hidden md:inline-flex items-center gap-2 text-[11px] tracking-[0.16em] uppercase border-b border-[#0A0A0A] pb-0.5">
                        See all <ArrowUpRight className="w-4 h-4" strokeWidth={1.5} />
                    </Link>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-x-6 gap-y-12">
                    {loading
                        ? Array.from({ length: 8 }).map((_, i) => <ProductSkeleton key={i} />)
                        : featured.map((p, i) => <ProductCard key={p.id} product={p} index={i} />)}
                </div>
            </section>

            {/* AI experiences split */}
            <section className="border-t border-[#E5E5E5]">
                <div className="max-w-7xl mx-auto px-6 md:px-10 py-20 md:py-28 grid md:grid-cols-12 gap-10">
                    <div className="md:col-span-7 ai-panel p-8 md:p-14 relative overflow-hidden">
                        <div className="eyebrow mb-5 flex items-center gap-2">
                            <Wand2 className="w-3.5 h-3.5" strokeWidth={1.5} /> AI Try-On Studio
                        </div>
                        <h3 className="font-display text-3xl md:text-5xl tracking-tight leading-tight max-w-md">
                            See it on you, before it ships.
                        </h3>
                        <p className="mt-5 text-[#555] max-w-md leading-relaxed">
                            Upload a photo. Choose a garment. Our model renders a photorealistic preview — fabric drape, your pose, your light.
                        </p>
                        <Link to="/tryon" className="btn-primary mt-8" data-testid="cta-tryon-btn">
                            Try a piece on <ArrowUpRight className="w-4 h-4" strokeWidth={1.8} />
                        </Link>
                        <img src={TRYON_IMG} alt="Try-on" className="absolute -right-10 -bottom-10 w-72 md:w-96 opacity-90 pointer-events-none" />
                    </div>
                    <div className="md:col-span-5 bg-[#0A0A0A] text-white p-8 md:p-14 flex flex-col justify-between">
                        <div>
                            <div className="eyebrow text-white/60 mb-5 flex items-center gap-2">
                                <MessageSquare className="w-3.5 h-3.5" strokeWidth={1.5} /> AI Stylist
                            </div>
                            <h3 className="font-display text-3xl md:text-4xl tracking-tight leading-tight">
                                A stylist who knows your closet, and your weekend.
                            </h3>
                            <p className="mt-5 text-white/70 leading-relaxed">
                                Ask for an outfit for tomorrow's gallery opening. Get pairings, colours, and links — instantly.
                            </p>
                        </div>
                        <Link to="/assistant" className="mt-10 inline-flex items-center gap-2 text-[11px] tracking-[0.18em] uppercase border-b border-white pb-0.5 self-start hover:opacity-80" data-testid="cta-assistant-btn">
                            Talk to your stylist <ArrowUpRight className="w-4 h-4" strokeWidth={1.5} />
                        </Link>
                    </div>
                </div>
            </section>

            {/* Editorial closing */}
            <section className="max-w-5xl mx-auto px-6 md:px-10 py-24 md:py-32 text-center">
                <div className="eyebrow mb-6">Manifesto</div>
                <p className="font-display text-3xl md:text-4xl lg:text-5xl leading-[1.15] tracking-tight">
                    Fashion shouldn't shout. It should arrive precisely, fit perfectly, and stay quietly extraordinary.
                </p>
            </section>
        </div>
    );
}
