import React from "react";

export const ProductSkeleton = () => (
    <div className="block">
        <div className="skeleton aspect-[3/4]" />
        <div className="skeleton h-3 w-1/3 mt-4" />
        <div className="skeleton h-5 w-3/4 mt-2" />
    </div>
);
