import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { Trash2, ShieldCheck, ShieldOff } from "lucide-react";
import { toast } from "sonner";

export default function AdminUsers() {
    const { user: me } = useAuth();
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);

    const refresh = () => {
        setLoading(true);
        api.get("/admin/users")
            .then((r) => setUsers(r.data))
            .finally(() => setLoading(false));
    };

    useEffect(() => {
        refresh();
    }, []);

    const setRole = async (id, role) => {
        try {
            await api.patch(`/admin/users/${id}`, { role });
            toast.success(`Role updated → ${role}`);
            refresh();
        } catch (e) {
            toast.error(e?.response?.data?.detail || "Could not update role");
        }
    };

    const del = async (id, name) => {
        if (!confirm(`Delete ${name}? This is permanent.`)) return;
        try {
            await api.delete(`/admin/users/${id}`);
            toast.success("User deleted");
            refresh();
        } catch (e) {
            toast.error(e?.response?.data?.detail || "Delete failed");
        }
    };

    return (
        <div className="max-w-5xl mx-auto px-6 md:px-10 py-10 md:py-14" data-testid="admin-users-page">
            <div className="eyebrow mb-2">Admin · Community</div>
            <h1 className="font-display text-4xl sm:text-5xl tracking-tight mb-10">Users</h1>

            {loading ? (
                <div className="grid gap-3">
                    {Array.from({ length: 4 }).map((_, i) => <div key={i} className="skeleton h-16" />)}
                </div>
            ) : (
                <div className="border-t border-[#E5E5E5]">
                    {users.map((u) => {
                        const isMe = u.id === me?.id;
                        const isAdmin = u.role === "admin";
                        return (
                            <div key={u.id} className="flex items-center gap-4 py-4 border-b border-[#E5E5E5]" data-testid={`admin-user-row-${u.id}`}>
                                <div className="w-10 h-10 rounded-full bg-[#F8F8F7] flex items-center justify-center font-display text-lg shrink-0">
                                    {u.name?.[0]?.toUpperCase()}
                                </div>
                                <div className="flex-1 min-w-0">
                                    <div className="font-medium truncate">{u.name}{isMe && <span className="text-xs text-[#888] ml-2 normal-case">(you)</span>}</div>
                                    <div className="text-xs text-[#555] truncate">{u.email}</div>
                                </div>
                                <span className={`text-[10px] uppercase tracking-[0.16em] px-2 py-1 ${isAdmin ? "bg-[#0A0A0A] text-white" : "bg-[#F8F8F7]"}`}>
                                    {u.role}
                                </span>
                                <button
                                    onClick={() => setRole(u.id, isAdmin ? "user" : "admin")}
                                    disabled={isMe && isAdmin}
                                    className="text-[#555] hover:text-[#0A0A0A] disabled:opacity-30 disabled:cursor-not-allowed p-2"
                                    title={isAdmin ? "Demote to user" : "Promote to admin"}
                                    data-testid={`admin-toggle-role-${u.id}`}
                                >
                                    {isAdmin ? <ShieldOff className="w-4 h-4" /> : <ShieldCheck className="w-4 h-4" />}
                                </button>
                                <button
                                    onClick={() => del(u.id, u.name)}
                                    disabled={isMe}
                                    className="text-[#555] hover:text-[#D90429] disabled:opacity-30 disabled:cursor-not-allowed p-2"
                                    title="Delete user"
                                    data-testid={`admin-delete-user-${u.id}`}
                                >
                                    <Trash2 className="w-4 h-4" />
                                </button>
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
