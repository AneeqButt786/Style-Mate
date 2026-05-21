import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { toast } from "sonner";

export default function LoginPage() {
    const { login } = useAuth();
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [loading, setLoading] = useState(false);
    const navigate = useNavigate();
    const location = useLocation();
    const from = location.state?.from?.pathname || "/";

    const submit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            await login(email, password);
            toast.success("Welcome back");
            navigate(from, { replace: true });
        } catch (err) {
            toast.error(err?.response?.data?.detail || "Sign in failed");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="max-w-5xl mx-auto px-6 md:px-10 py-16 md:py-24 grid md:grid-cols-2 gap-14 items-center" data-testid="login-page">
            <div>
                <div className="eyebrow mb-4">Sign in</div>
                <h1 className="font-display text-4xl sm:text-5xl tracking-tight leading-tight">A wardrobe that knows its owner.</h1>
                <p className="text-[#555] mt-6 max-w-md leading-relaxed">
                    Sign in to access your saved pieces, recent try-ons, and personalised stylist sessions.
                </p>
            </div>
            <form onSubmit={submit} className="space-y-6 max-w-sm w-full">
                <div>
                    <label className="label-eyebrow">Email</label>
                    <input className="input-line" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} data-testid="login-email" />
                </div>
                <div>
                    <label className="label-eyebrow">Password</label>
                    <input className="input-line" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} data-testid="login-password" />
                </div>
                <button type="submit" disabled={loading} className="btn-primary w-full justify-center" data-testid="login-submit">
                    {loading ? "Signing in…" : "Sign In"}
                </button>
                <div className="text-sm text-[#555]">
                    New here?{" "}
                    <Link to="/register" className="text-[#0A0A0A] border-b border-[#0A0A0A] pb-0.5" data-testid="register-link">
                        Create an account
                    </Link>
                </div>
            </form>
        </div>
    );
}
