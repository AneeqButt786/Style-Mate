import React, { useEffect, useState, useRef } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { api } from "../lib/api";
import { Upload, Wand2, ImageIcon, Sparkles } from "lucide-react";
import { toast } from "sonner";

const fileToBase64 = (file) =>
    new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
            const res = reader.result;
            const b64 = typeof res === "string" ? res.split(",")[1] : "";
            resolve(b64);
        };
        reader.onerror = reject;
        reader.readAsDataURL(file);
    });

export default function TryOnPage() {
    const [params] = useSearchParams();
    const [products, setProducts] = useState([]);
    const [selected, setSelected] = useState(params.get("product") || "");
    const [userImage, setUserImage] = useState(null);
    const [userImageB64, setUserImageB64] = useState(null);
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(false);
    const [history, setHistory] = useState([]);
    const fileRef = useRef();

    useEffect(() => {
        api.get("/products").then((r) => {
            setProducts(r.data);
            if (!selected && r.data.length) setSelected(r.data[0].id);
        });
        api.get("/tryon/history").then((r) => setHistory(r.data)).catch(() => {});
    }, []);

    const onFile = async (file) => {
        if (!file) return;
        if (file.size > 8 * 1024 * 1024) {
            toast.error("Image too large. Try one under 8MB.");
            return;
        }
        const url = URL.createObjectURL(file);
        setUserImage(url);
        const b64 = await fileToBase64(file);
        setUserImageB64(b64);
    };

    const runTryOn = async () => {
        if (!userImageB64) return toast.error("Upload a photo first");
        if (!selected) return toast.error("Pick a garment first");
        setLoading(true);
        setResult(null);
        try {
            const { data } = await api.post("/tryon", { product_id: selected, user_image_base64: userImageB64 });
            setResult(data);
            toast.success("Try-on rendered");
            api.get("/tryon/history").then((r) => setHistory(r.data));
        } catch (e) {
            toast.error(e?.response?.data?.detail || "Try-on failed. Try another photo.");
        } finally {
            setLoading(false);
        }
    };

    const selectedProduct = products.find((p) => p.id === selected);

    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-12 md:py-16" data-testid="tryon-page">
            <div className="eyebrow mb-3 flex items-center gap-2"><Sparkles className="w-3.5 h-3.5" /> AI Studio</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight leading-none mb-3">Try-On Studio</h1>
            <p className="text-[#555] max-w-xl mb-10 md:mb-14">
                Upload a clear, well-lit photo of yourself (waist-up works best). Pick a piece. We'll render you wearing it — photo-realistically.
            </p>

            <div className="grid md:grid-cols-12 gap-10">
                {/* Upload */}
                <div className="md:col-span-4">
                    <div className="eyebrow mb-3">1 · Your Photo</div>
                    <div
                        className="aspect-[3/4] bg-[#F8F8F7] border border-dashed border-[#CCC] hover:border-[#0A0A0A] transition flex flex-col items-center justify-center cursor-pointer overflow-hidden"
                        onClick={() => fileRef.current?.click()}
                        data-testid="upload-zone"
                    >
                        {userImage ? (
                            <img src={userImage} alt="you" className="w-full h-full object-cover" />
                        ) : (
                            <div className="text-center px-6">
                                <Upload className="w-7 h-7 mx-auto mb-3" strokeWidth={1.5} />
                                <div className="text-sm">Drag or click to upload</div>
                                <div className="text-xs text-[#888] mt-1">JPG / PNG · up to 8MB</div>
                            </div>
                        )}
                    </div>
                    <input
                        ref={fileRef}
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={(e) => onFile(e.target.files?.[0])}
                        data-testid="upload-input"
                    />
                    {userImage && (
                        <button
                            className="mt-3 text-xs text-[#555] underline underline-offset-2"
                            onClick={() => {
                                setUserImage(null);
                                setUserImageB64(null);
                            }}
                            data-testid="upload-clear"
                        >
                            Replace photo
                        </button>
                    )}
                </div>

                {/* Garment picker */}
                <div className="md:col-span-4">
                    <div className="eyebrow mb-3">2 · Pick a Garment</div>
                    <div className="grid grid-cols-3 gap-2 max-h-[480px] overflow-y-auto no-scrollbar pr-1">
                        {products.map((p) => (
                            <button
                                key={p.id}
                                onClick={() => setSelected(p.id)}
                                className={`bg-[#F8F8F7] aspect-square overflow-hidden border-2 transition ${selected === p.id ? "border-[#0A0A0A]" : "border-transparent hover:border-[#CCC]"}`}
                                data-testid={`tryon-pick-${p.id}`}
                            >
                                <img src={p.images[0]} alt={p.name} className="w-full h-full object-cover" />
                            </button>
                        ))}
                    </div>
                    {selectedProduct && (
                        <div className="mt-4 p-4 bg-[#F8F8F7]">
                            <div className="eyebrow">{selectedProduct.brand}</div>
                            <div className="font-display text-lg leading-tight mt-1">{selectedProduct.name}</div>
                            <div className="font-mono text-sm mt-1">${selectedProduct.price.toFixed(0)}</div>
                        </div>
                    )}
                </div>

                {/* Result */}
                <div className="md:col-span-4">
                    <div className="eyebrow mb-3">3 · Result</div>
                    <div className="aspect-[3/4] bg-[#F8F8F7] flex items-center justify-center relative overflow-hidden">
                        {loading ? (
                            <div className="text-center px-6">
                                <div className="skeleton w-full h-full absolute inset-0" />
                                <div className="relative z-10 bg-white/80 backdrop-blur p-4 inline-block">
                                    <Wand2 className="w-5 h-5 mx-auto mb-2 animate-pulse" strokeWidth={1.5} />
                                    <div className="text-sm">Rendering you in this piece…</div>
                                    <div className="text-xs text-[#888] mt-1">10–20 seconds</div>
                                </div>
                            </div>
                        ) : result ? (
                            <img
                                src={`data:image/png;base64,${result.result_image_base64}`}
                                alt="try-on"
                                className="w-full h-full object-cover"
                                data-testid="tryon-result-image"
                            />
                        ) : (
                            <div className="text-center px-6 text-[#888]">
                                <ImageIcon className="w-7 h-7 mx-auto mb-2" strokeWidth={1.5} />
                                <div className="text-sm">Your try-on will appear here</div>
                            </div>
                        )}
                    </div>
                    <button
                        className="btn-ai w-full justify-center mt-4"
                        onClick={runTryOn}
                        disabled={loading || !userImageB64 || !selected}
                        data-testid="run-tryon-btn"
                    >
                        <Wand2 className="w-4 h-4" strokeWidth={1.8} /> {loading ? "Rendering…" : "Generate Try-On"}
                    </button>
                    {result && selectedProduct && (
                        <Link to={`/product/${selectedProduct.id}`} className="btn-secondary w-full justify-center mt-3">
                            View garment
                        </Link>
                    )}
                </div>
            </div>

            {history.length > 0 && (
                <section className="mt-24">
                    <div className="eyebrow mb-4">Recent renders</div>
                    <div className="grid grid-cols-3 md:grid-cols-6 gap-4">
                        {history.map((h) => (
                            <div key={h.id} className="aspect-[3/4] bg-[#F8F8F7] overflow-hidden">
                                <img src={`data:image/png;base64,${h.result_image_base64}`} alt="prev" className="w-full h-full object-cover" />
                            </div>
                        ))}
                    </div>
                </section>
            )}
        </div>
    );
}
