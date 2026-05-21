import React, { useEffect, useState } from "react";
import { api } from "../lib/api";

export default function AdminUsers() {
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.get("/admin/users")
            .then((r) => setUsers(r.data))
            .finally(() => setLoading(false));
    }, []);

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
                    {users.map((u) => (
                        <div key={u.id} className="flex items-center gap-5 py-4 border-b border-[#E5E5E5]" data-testid={`admin-user-row-${u.id}`}>
                            <div className="w-10 h-10 rounded-full bg-[#F8F8F7] flex items-center justify-center font-display text-lg shrink-0">
                                {u.name?.[0]?.toUpperCase()}
                            </div>
                            <div className="flex-1 min-w-0">
                                <div className="font-medium truncate">{u.name}</div>
                                <div className="text-xs text-[#555] truncate">{u.email}</div>
                            </div>
                            <span
                                className={`text-[10px] uppercase tracking-[0.16em] px-2 py-1 ${u.role === "admin" ? "bg-[#0A0A0A] text-white" : "bg-[#F8F8F7]"}`}
                            >
                                {u.role}
                            </span>
                            <div className="text-xs text-[#888] hidden md:block">
                                {u.created_at ? new Date(u.created_at).toLocaleDateString() : ""}
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
