"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, formatAud, ProductSearchResult } from "@/lib/api";

export default function DealsPage() {
  const [items, setItems] = useState<ProductSearchResult[]>([]);
  const [brand, setBrand] = useState("");
  const [category, setCategory] = useState("");
  const [minDiscount, setMinDiscount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .deals({
        brand: brand || undefined,
        category: category || undefined,
        min_discount: minDiscount || undefined,
      })
      .then((data) => {
        setItems(data.items);
        setError(null);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed"))
      .finally(() => setLoading(false));
  }, [brand, category, minDiscount]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 md:px-6">
      <h1 className="font-display text-4xl md:text-5xl">Best Deals</h1>
      <p className="mt-2 max-w-2xl text-charcoal/60">
        Clearance tags and discounts are based on verified historical prices or retailer reference
        prices. We do not manufacture discount percentages.
      </p>

      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <input
          value={brand}
          onChange={(e) => setBrand(e.target.value)}
          placeholder="Brand"
          className="border border-charcoal/15 bg-white px-3 py-2 text-sm"
        />
        <input
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          placeholder="Category"
          className="border border-charcoal/15 bg-white px-3 py-2 text-sm"
        />
        <input
          value={minDiscount}
          onChange={(e) => setMinDiscount(e.target.value)}
          placeholder="Min discount %"
          type="number"
          className="border border-charcoal/15 bg-white px-3 py-2 text-sm"
        />
      </div>

      {loading && <p className="mt-8 text-charcoal/55">Loading deals…</p>}
      {error && <p className="mt-8 text-signal">{error}</p>}
      {!loading && items.length === 0 && (
        <div className="mt-8 border border-dashed border-charcoal/20 px-4 py-10 text-charcoal/60">
          No verified deals yet. Collect products and price history first.
        </div>
      )}

      <div className="mt-8 divide-y divide-charcoal/10 border-y border-charcoal/10">
        {items.map((item) => (
          <Link
            key={`${item.id}-${item.variant_id}`}
            href={`/product/${item.id}${item.variant_id ? `?variant=${item.variant_id}` : ""}`}
            className="flex flex-col gap-2 py-5 transition hover:bg-white/60 md:flex-row md:items-center md:justify-between"
          >
            <div>
              <div className="text-xs uppercase tracking-wide text-charcoal/45">{item.brand}</div>
              <div className="font-display text-2xl">{item.name}</div>
              <div className="text-sm text-charcoal/55">
                {[item.size, item.colour, item.condition].filter(Boolean).join(" · ")}
              </div>
            </div>
            <div className="text-left md:text-right">
              <div className="font-display text-3xl">{formatAud(item.cheapest_price_aud)}</div>
              {item.discount_percent != null && (
                <div className="text-signal">{item.discount_percent}% off verified</div>
              )}
              {item.is_clearance && <div className="text-xs uppercase text-charcoal/45">Clearance</div>}
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
