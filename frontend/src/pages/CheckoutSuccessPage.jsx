import React, { useEffect, useRef, useState } from "react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useCart } from "../context/CartContext";
import { CheckCircle2, XCircle, Loader2 } from "lucide-react";

const POLL_INTERVAL = 2000;
const MAX_ATTEMPTS = 12;

export default function CheckoutSuccessPage() {
    const [params] = useSearchParams();
    const sessionId = params.get("session_id");
    const navigate = useNavigate();
    const { refresh } = useCart();
    const [status, setStatus] = useState("pending"); // pending | paid | failed | expired
    const [orderId, setOrderId] = useState(null);
    const [attempts, setAttempts] = useState(0);
    const stoppedRef = useRef(false);

    useEffect(() => {
        if (!sessionId) {
            setStatus("failed");
            return;
        }
        let cur = 0;
        const tick = async () => {
            if (stoppedRef.current) return;
            try {
                const { data } = await api.get(`/payments/status/${sessionId}`);
                cur += 1;
                setAttempts(cur);
                if (data.payment_status === "paid") {
                    setStatus("paid");
                    setOrderId(data.order_id);
                    refresh();
                    return;
                }
                if (data.status === "expired") {
                    setStatus("expired");
                    return;
                }
                if (cur >= MAX_ATTEMPTS) {
                    setStatus("timeout");
                    return;
                }
                setTimeout(tick, POLL_INTERVAL);
            } catch (e) {
                setStatus("failed");
            }
        };
        tick();
        return () => {
            stoppedRef.current = true;
        };
    }, [sessionId, refresh]);

    return (
        <div className="max-w-2xl mx-auto px-6 md:px-10 py-20 md:py-28 text-center" data-testid="checkout-success-page">
            {status === "pending" && (
                <div>
                    <Loader2 className="w-12 h-12 mx-auto mb-6 animate-spin text-[#555]" strokeWidth={1.5} />
                    <div className="eyebrow mb-3">Processing</div>
                    <h1 className="font-display text-3xl sm:text-4xl tracking-tight mb-4">Confirming your payment…</h1>
                    <p className="text-[#555]">Hold on a moment — we're talking to your bank ({attempts}/{MAX_ATTEMPTS}).</p>
                </div>
            )}

            {status === "paid" && (
                <div className="sm-fade-up" data-testid="payment-success">
                    <CheckCircle2 className="w-14 h-14 mx-auto mb-6 text-[#2D6A4F]" strokeWidth={1.5} />
                    <div className="eyebrow mb-3">Confirmed</div>
                    <h1 className="font-display text-4xl sm:text-5xl tracking-tight mb-4">Thank you for your order.</h1>
                    <p className="text-[#555] mb-2">A confirmation has been sent to your email.</p>
                    {orderId && (
                        <p className="font-mono text-sm text-[#0A0A0A] mb-10">Order #{orderId.slice(0, 8)}</p>
                    )}
                    <div className="flex flex-col sm:flex-row gap-3 justify-center mt-8">
                        <Link to="/profile" className="btn-primary">View your orders</Link>
                        <Link to="/shop" className="btn-secondary">Continue shopping</Link>
                    </div>
                </div>
            )}

            {(status === "failed" || status === "expired" || status === "timeout") && (
                <div data-testid="payment-failed">
                    <XCircle className="w-12 h-12 mx-auto mb-6 text-[#D90429]" strokeWidth={1.5} />
                    <div className="eyebrow mb-3">{status}</div>
                    <h1 className="font-display text-3xl sm:text-4xl tracking-tight mb-4">
                        {status === "expired" ? "Your session expired." : "We couldn't confirm your payment."}
                    </h1>
                    <p className="text-[#555] mb-8">No charges were made. You can try again from your bag.</p>
                    <button onClick={() => navigate("/cart")} className="btn-primary">Back to bag</button>
                </div>
            )}
        </div>
    );
}
