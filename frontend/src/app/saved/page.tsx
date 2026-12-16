"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, formatAud } from "@/lib/api";
import { getClientKey } from "@/lib/clientKey";

type Saved = {
  id: number;
  product_id: number | null;
  product_name: string | null;
  brand: string | null;
  cheapest_price_aud: string | number | null;
};

export default function SavedPage() {
  const [items, setItems] = useState<Saved[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      const data = (await api.saved.list(getClientKey())) as Saved[];
      setItems(data);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load");
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 md:px-6">
      <h1 className="font-display text-4xl md:text-5xl">Saved products</h1>
      <p className="mt-2 text-charcoal/60">
        Watchlist is stored against a local browser key — no account required.
      </p>
      {error && <p className="mt-4 text-signal">{error}</p>}
      {items.length === 0 ? (
        <div className="mt-8 border border-dashed border-charcoal/20 px-4 py-10 text-charcoal/60">
          Nothing saved yet. Open a product and choose Save Product.
        </div>
      ) : (
        <ul className="mt-8 divide-y divide-charcoal/10 border-y border-charcoal/10">
          {items.map((item) => (
            <li key={item.id} className="flex items-center justify-between gap-4 py-4">
              <div>
                <div className="text-xs uppercase text-charcoal/45">{item.brand}</div>
                <Link
                  href={item.product_id ? `/product/${item.product_id}` : "/search"}
                  className="font-display text-2xl hover:text-signal"
                >
                  {item.product_name || `Product #${item.product_id}`}
                </Link>
                <div className="text-sm text-charcoal/55">
                  From {formatAud(item.cheapest_price_aud)}
                </div>
              </div>
              <button
                type="button"
                className="text-sm text-charcoal/50 hover:text-signal"
                onClick={async () => {
                  await api.saved.remove(item.id, getClientKey());
                  load();
                }}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
