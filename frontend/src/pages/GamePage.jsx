import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Heart, X, RefreshCw, Sparkles } from "lucide-react";
import { api } from "../lib/api";
import { toast } from "sonner";

export default function GamePage() {
    const [deck, setDeck] = useState([]);
    const [idx, setIdx] = useState(0);
    const [loading, setLoading] = useState(true);
    const [counts, setCounts] = useState({ love: 0, pass: 0 });
    const [last, setLast] = useState(null);

    const loadDeck = async () => {
        setLoading(true);
        try {
            const { data } = await api.get("/outfits/deck", { params: { count: 12 } });
            setDeck(data);
            setIdx(0);
        } catch (e) {
            toast.error("Could not load outfits");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        loadDeck();
    }, []);

    const rate = async (action) => {
        const current = deck[idx];
        if (!current) return;
        setLast(action);
        setCounts((c) => ({ ...c, [action]: c[action] + 1 }));
        try {
            await api.post("/outfits/rate", { item_ids: current.item_ids, action });
        } catch (e) {
            // silent
        }
        setTimeout(() => setLast(null), 350);
        setIdx((i) => i + 1);
    };

    const current = deck[idx];
    const done = !loading && idx >= deck.length;

    return (
        <div className="max-w-4xl mx-auto px-6 md:px-10 py-12 md:py-16" data-testid="game-page">
            <div className="eyebrow mb-3 flex items-center gap-2"><Sparkles className="w-3.5 h-3.5" /> Style Deck</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight mb-3">Love or pass.</h1>
            <p className="text-[#555] max-w-xl mb-10 md:mb-14">
                Train your StyleMate. Swipe through AI-paired looks — your taste shapes your recommendations and the season's trends.
            </p>

            <div className="grid md:grid-cols-12 gap-10 items-start">
                <div className="md:col-span-8">
                    {loading ? (
                        <div className="skeleton aspect-[4/5] w-full max-w-md mx-auto" />
                    ) : done ? (
                        <div className="ai-panel p-10 md:p-14 text-center" data-testid="deck-done">
                            <div className="eyebrow mb-3">Round complete</div>
                            <h2 className="font-display text-3xl md:text-4xl tracking-tight mb-6">Thanks for sharing your taste.</h2>
                            <p className="text-[#555] mb-8">Your votes refine your personalized recommendations across the boutique.</p>
                            <div className="flex justify-center gap-3 flex-wrap">
                                <button onClick={loadDeck} className="btn-primary" data-testid="reload-deck-btn">
                                    <RefreshCw className="w-4 h-4" strokeWidth={1.8} /> Another round
                                </button>
                                <Link to="/shop" className="btn-secondary">Back to shop</Link>
                            </div>
                        </div>
                    ) : current ? (
                        <div className={`relative ${last === "love" ? "animate-[sm-fade_300ms]" : ""}`} data-testid={`game-card-${idx}`}>
                            <div className="bg-[#F8F8F7] p-3 md:p-4 relative overflow-hidden">
                                <div className={`grid ${current.items.length === 1 ? "grid-cols-1" : current.items.length === 2 ? "grid-cols-2" : "grid-cols-3"} gap-3`}>
                                    {current.items.map((it) => (
                                        <div key={it.id} className="bg-white aspect-[3/4] overflow-hidden">
                                            <img src={it.images[0]} alt={it.name} className="w-full h-full object-cover" />
                                        </div>
                                    ))}
                                </div>
                                <div className="mt-4 px-2 pb-2">
                                    <div className="eyebrow mb-2">Look {idx + 1} / {deck.length}</div>
                                    <div className="flex flex-wrap gap-x-6 gap-y-1">
                                        {current.items.map((it) => (
                                            <div key={it.id} className="text-sm">
                                                <span className="font-display">{it.name}</span>
                                                <span className="text-[#888] ml-2 font-mono text-xs">${it.price.toFixed(0)}</span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                                {last === "love" && (
                                    <div className="absolute top-6 left-6 bg-[#0A0A0A] text-white text-xs uppercase tracking-[0.18em] px-3 py-2 rotate-[-8deg]">
                                        Love
                                    </div>
                                )}
                                {last === "pass" && (
                                    <div className="absolute top-6 right-6 bg-[#D90429] text-white text-xs uppercase tracking-[0.18em] px-3 py-2 rotate-[8deg]">
                                        Pass
                                    </div>
                                )}
                            </div>
                            <div className="flex items-center justify-center gap-6 mt-8">
                                <button
                                    onClick={() => rate("pass")}
                                    className="w-16 h-16 border-2 border-[#0A0A0A] hover:bg-[#0A0A0A] hover:text-white transition flex items-center justify-center group"
                                    aria-label="Pass"
                                    data-testid="vote-pass-btn"
                                >
                                    <X className="w-6 h-6" strokeWidth={1.5} />
                                </button>
                                <button
                                    onClick={() => rate("love")}
                                    className="w-20 h-20 bg-[#0A0A0A] text-white hover:bg-[#333] transition flex items-center justify-center"
                                    aria-label="Love"
                                    data-testid="vote-love-btn"
                                >
                                    <Heart className="w-7 h-7" strokeWidth={1.5} />
                                </button>
                            </div>
                        </div>
                    ) : null}
                </div>

                <aside className="md:col-span-4 space-y-4">
                    <div className="bg-[#F8F8F7] p-6">
                        <div className="eyebrow mb-3">This round</div>
                        <div className="flex items-center justify-between mb-2">
                            <span className="text-sm">Loved</span>
                            <span className="font-mono text-xl tabular-nums">{counts.love}</span>
                        </div>
                        <div className="flex items-center justify-between">
                            <span className="text-sm">Passed</span>
                            <span className="font-mono text-xl tabular-nums">{counts.pass}</span>
                        </div>
                    </div>
                    <div className="bg-[#0A0A0A] text-white p-6">
                        <div className="eyebrow !text-white/60 mb-2">Pro tip</div>
                        <p className="text-sm leading-relaxed text-white/80">
                            Each "love" refines your personalised picks across the shop, your stylist, and your for-you feed.
                        </p>
                    </div>
                </aside>
            </div>
        </div>
    );
}
