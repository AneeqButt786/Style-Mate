import React, { useEffect, useState, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { ProductCard } from "../components/ProductCard";
import { ProductSkeleton } from "../components/ProductSkeleton";
import { Search, X } from "lucide-react";

export default function ShopPage() {
    const [searchParams, setSearchParams] = useSearchParams();
    const [products, setProducts] = useState([]);
    const [facets, setFacets] = useState({ categories: [], brands: [], colors: [], genders: [], sizes: [] });
    const [loading, setLoading] = useState(true);
    const [q, setQ] = useState(searchParams.get("q") || "");

    const filters = useMemo(() => ({
        q: searchParams.get("q") || undefined,
        category: searchParams.get("category") || undefined,
        gender: searchParams.get("gender") || undefined,
        brand: searchParams.get("brand") || undefined,
        color: searchParams.get("color") || undefined,
        size: searchParams.get("size") || undefined,
        min_price: searchParams.get("min_price") || undefined,
        max_price: searchParams.get("max_price") || undefined,
    }), [searchParams]);

    useEffect(() => {
        api.get("/products/facets").then((r) => setFacets(r.data));
    }, []);

    useEffect(() => {
        setLoading(true);
        api.get("/products", { params: filters })
            .then((r) => setProducts(r.data))
            .finally(() => setLoading(false));
    }, [filters]);

    const setParam = (key, value) => {
        const next = new URLSearchParams(searchParams);
        if (value === undefined || value === null || value === "") next.delete(key);
        else next.set(key, value);
        setSearchParams(next, { replace: true });
    };

    const clearAll = () => setSearchParams({}, { replace: true });

    const FilterGroup = ({ label, paramKey, options }) => {
        const current = searchParams.get(paramKey);
        return (
            <div className="mb-8">
                <div className="eyebrow mb-3">{label}</div>
                <div className="flex flex-wrap gap-2">
                    {options.map((opt) => {
                        const active = current === opt;
                        return (
                            <button
                                key={opt}
                                onClick={() => setParam(paramKey, active ? "" : opt)}
                                className={`text-xs px-3 py-2 border transition ${
                                    active
                                        ? "bg-[#0A0A0A] text-white border-[#0A0A0A]"
                                        : "bg-white text-[#0A0A0A] border-[#E5E5E5] hover:border-[#0A0A0A]"
                                }`}
                                data-testid={`filter-${paramKey}-${opt}`}
                            >
                                {opt}
                            </button>
                        );
                    })}
                </div>
            </div>
        );
    };

    const activeCount = Array.from(searchParams.keys()).filter(k => searchParams.get(k)).length;

    return (
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-12 md:py-16" data-testid="shop-page">
            <div className="mb-10 md:mb-14">
                <div className="eyebrow mb-3">The Edit</div>
                <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight">All Garments</h1>
            </div>

            <div className="flex items-center gap-3 mb-10 max-w-lg">
                <div className="relative flex-1">
                    <Search className="w-4 h-4 absolute left-0 top-1/2 -translate-y-1/2 text-[#888]" strokeWidth={1.5} />
                    <input
                        value={q}
                        onChange={(e) => setQ(e.target.value)}
                        onKeyDown={(e) => {
                            if (e.key === "Enter") setParam("q", q);
                        }}
                        placeholder="Search garments, brands, occasions…"
                        className="input-line pl-7"
                        data-testid="shop-search-input"
                    />
                </div>
                <button className="btn-primary !py-3 !px-5" onClick={() => setParam("q", q)} data-testid="shop-search-btn">
                    Search
                </button>
            </div>

            <div className="grid md:grid-cols-12 gap-10">
                <aside className="md:col-span-3" data-testid="shop-filters">
                    <div className="flex items-center justify-between mb-6">
                        <div className="eyebrow">Filter</div>
                        {activeCount > 0 && (
                            <button onClick={clearAll} className="text-xs text-[#555] hover:text-[#0A0A0A] flex items-center gap-1" data-testid="clear-filters-btn">
                                <X className="w-3 h-3" /> Clear
                            </button>
                        )}
                    </div>
                    <FilterGroup label="Category" paramKey="category" options={facets.categories} />
                    <FilterGroup label="Gender" paramKey="gender" options={facets.genders} />
                    <FilterGroup label="Brand" paramKey="brand" options={facets.brands} />
                    <FilterGroup label="Color" paramKey="color" options={facets.colors} />
                    <FilterGroup label="Size" paramKey="size" options={facets.sizes} />
                    <div className="mb-2">
                        <div className="eyebrow mb-3">Price</div>
                        <div className="flex gap-2">
                            <input
                                className="input-line"
                                placeholder="Min"
                                type="number"
                                defaultValue={searchParams.get("min_price") || ""}
                                onBlur={(e) => setParam("min_price", e.target.value)}
                                data-testid="filter-min-price"
                            />
                            <input
                                className="input-line"
                                placeholder="Max"
                                type="number"
                                defaultValue={searchParams.get("max_price") || ""}
                                onBlur={(e) => setParam("max_price", e.target.value)}
                                data-testid="filter-max-price"
                            />
                        </div>
                    </div>
                </aside>

                <main className="md:col-span-9">
                    <div className="text-sm text-[#555] mb-6" data-testid="shop-count">{loading ? "Loading…" : `${products.length} pieces`}</div>
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-x-6 gap-y-12">
                        {loading
                            ? Array.from({ length: 9 }).map((_, i) => <ProductSkeleton key={i} />)
                            : products.length === 0
                                ? <div className="col-span-full py-20 text-center text-[#555]">No matching garments. Try fewer filters.</div>
                                : products.map((p, i) => <ProductCard key={p.id} product={p} index={i} />)}
                    </div>
                </main>
            </div>
        </div>
    );
}
