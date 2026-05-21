import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { toast } from "sonner";

export default function RegisterPage() {
    const { register } = useAuth();
    const [name, setName] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [loading, setLoading] = useState(false);
    const navigate = useNavigate();

    const submit = async (e) => {
        e.preventDefault();
        if (password.length < 6) {
            toast.error("Password must be at least 6 characters");
            return;
        }
        setLoading(true);
        try {
            await register(name, email, password);
            toast.success("Welcome to StyleMate");
            navigate("/");
        } catch (err) {
            toast.error(err?.response?.data?.detail || "Registration failed");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="max-w-5xl mx-auto px-6 md:px-10 py-16 md:py-24 grid md:grid-cols-2 gap-14 items-center" data-testid="register-page">
            <div>
                <div className="eyebrow mb-4">Create account</div>
                <h1 className="font-display text-4xl sm:text-5xl tracking-tight leading-tight">Begin your StyleMate.</h1>
                <p className="text-[#555] mt-6 max-w-md leading-relaxed">
                    Save pieces, train your personal stylist, and revisit your try-on history.
                </p>
            </div>
            <form onSubmit={submit} className="space-y-6 max-w-sm w-full">
                <div>
                    <label className="label-eyebrow">Full Name</label>
                    <input className="input-line" required value={name} onChange={(e) => setName(e.target.value)} data-testid="register-name" />
                </div>
                <div>
                    <label className="label-eyebrow">Email</label>
                    <input className="input-line" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} data-testid="register-email" />
                </div>
                <div>
                    <label className="label-eyebrow">Password</label>
                    <input className="input-line" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} data-testid="register-password" />
                    <div className="text-xs text-[#888] mt-2">Minimum 6 characters.</div>
                </div>
                <button type="submit" disabled={loading} className="btn-primary w-full justify-center" data-testid="register-submit">
                    {loading ? "Creating account…" : "Create Account"}
                </button>
                <div className="text-sm text-[#555]">
                    Already a member?{" "}
                    <Link to="/login" className="text-[#0A0A0A] border-b border-[#0A0A0A] pb-0.5">Sign in</Link>
                </div>
            </form>
        </div>
    );
}
