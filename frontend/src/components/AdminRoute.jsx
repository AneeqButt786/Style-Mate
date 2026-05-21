import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export const AdminRoute = ({ children }) => {
    const { user, loading } = useAuth();
    const location = useLocation();
    if (loading) {
        return (
            <div className="flex items-center justify-center min-h-[60vh]">
                <div className="text-[#555] eyebrow">Loading…</div>
            </div>
        );
    }
    if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
    if (user.role !== "admin") {
        return (
            <div className="max-w-3xl mx-auto px-6 md:px-10 py-24 text-center">
                <div className="eyebrow mb-3">403</div>
                <h1 className="font-display text-4xl mb-4">Admins only</h1>
                <p className="text-[#555]">You don't have access to this area.</p>
            </div>
        );
    }
    return children;
};
