import React, { useEffect, useState } from "react";
import { Star } from "lucide-react";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { toast } from "sonner";

const Stars = ({ value, size = 16, onChange }) => (
    <div className="flex items-center gap-0.5">
        {[1, 2, 3, 4, 5].map((n) => (
            <button
                key={n}
                type="button"
                onClick={onChange ? () => onChange(n) : undefined}
                className={onChange ? "cursor-pointer" : "cursor-default"}
                aria-label={`${n} star${n > 1 ? "s" : ""}`}
                data-testid={onChange ? `review-star-${n}` : undefined}
            >
                <Star
                    width={size}
                    height={size}
                    strokeWidth={1.5}
                    fill={n <= value ? "#0A0A0A" : "none"}
                    color="#0A0A0A"
                />
            </button>
        ))}
    </div>
);

export const ProductReviews = ({ productId }) => {
    const { user } = useAuth();
    const [reviews, setReviews] = useState([]);
    const [summary, setSummary] = useState({ avg_rating: 0, count: 0 });
    const [loading, setLoading] = useState(true);
    const [rating, setRating] = useState(5);
    const [comment, setComment] = useState("");
    const [posting, setPosting] = useState(false);

    const refresh = async () => {
        const [r, s] = await Promise.all([
            api.get(`/products/${productId}/reviews`),
            api.get(`/products/${productId}/rating-summary`),
        ]);
        setReviews(r.data);
        setSummary(s.data);
    };

    useEffect(() => {
        setLoading(true);
        refresh().finally(() => setLoading(false));
    }, [productId]);

    const submit = async (e) => {
        e.preventDefault();
        if (!user) {
            toast.error("Sign in to leave a review");
            return;
        }
        setPosting(true);
        try {
            await api.post(`/products/${productId}/reviews`, { rating, comment });
            toast.success("Review posted");
            setComment("");
            setRating(5);
            refresh();
        } catch (e) {
            toast.error("Could not post review");
        } finally {
            setPosting(false);
        }
    };

    return (
        <section className="mt-24 border-t border-[#E5E5E5] pt-16" data-testid="reviews-section">
            <div className="flex items-end justify-between mb-10">
                <div>
                    <div className="eyebrow mb-3">Reviews</div>
                    <h2 className="font-display text-3xl md:text-4xl tracking-tight">What people are saying</h2>
                </div>
                <div className="text-right">
                    <div className="flex items-center gap-2 justify-end">
                        <Stars value={Math.round(summary.avg_rating)} />
                        <span className="font-mono text-sm tabular-nums">{summary.avg_rating || "—"}</span>
                    </div>
                    <div className="text-xs text-[#555] mt-1">{summary.count} review{summary.count === 1 ? "" : "s"}</div>
                </div>
            </div>

            <div className="grid md:grid-cols-12 gap-10">
                <div className="md:col-span-7 space-y-6">
                    {loading ? (
                        <div className="skeleton h-24" />
                    ) : reviews.length === 0 ? (
                        <div className="text-[#555]">No reviews yet. Be the first.</div>
                    ) : (
                        reviews.map((r) => (
                            <div key={r.id} className="border-b border-[#E5E5E5] pb-6" data-testid={`review-${r.id}`}>
                                <div className="flex items-center justify-between mb-2">
                                    <div className="font-medium">{r.user_name}</div>
                                    <Stars value={r.rating} size={14} />
                                </div>
                                <p className="text-[#555] text-sm leading-relaxed">{r.comment}</p>
                                <div className="text-xs text-[#888] mt-2">{new Date(r.created_at).toLocaleDateString()}</div>
                            </div>
                        ))
                    )}
                </div>

                <form onSubmit={submit} className="md:col-span-5 bg-[#F8F8F7] p-6 md:p-8 h-fit" data-testid="review-form">
                    <div className="eyebrow mb-4">Write a review</div>
                    {!user ? (
                        <div className="text-sm text-[#555]">Sign in to leave a review.</div>
                    ) : (
                        <>
                            <div className="mb-5">
                                <label className="label-eyebrow">Rating</label>
                                <Stars value={rating} size={22} onChange={setRating} />
                            </div>
                            <div className="mb-5">
                                <label className="label-eyebrow">Comment</label>
                                <textarea
                                    className="input-line resize-none"
                                    rows={4}
                                    value={comment}
                                    onChange={(e) => setComment(e.target.value)}
                                    placeholder="How does it fit, drape, wear?"
                                    data-testid="review-comment"
                                />
                            </div>
                            <button className="btn-primary w-full justify-center" disabled={posting} data-testid="review-submit">
                                {posting ? "Posting…" : "Post review"}
                            </button>
                        </>
                    )}
                </form>
            </div>
        </section>
    );
};
