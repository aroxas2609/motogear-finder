"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { LazyImage } from "@/components/LazyImage";
import { formatAud, ProductSearchResult } from "@/lib/api";

type Props = {
  items: ProductSearchResult[];
};

function useVisibleCount() {
  const [visible, setVisible] = useState(1);
  useEffect(() => {
    const sync = () => {
      if (window.matchMedia("(min-width: 1024px)").matches) setVisible(3);
      else if (window.matchMedia("(min-width: 640px)").matches) setVisible(2);
      else setVisible(1);
    };
    sync();
    window.addEventListener("resize", sync);
    return () => window.removeEventListener("resize", sync);
  }, []);
  return visible;
}

export function DealsCarousel({ items }: Props) {
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const touchX = useRef<number | null>(null);
  // Dedupe by product+variant so carousel dots/slides never collide on keys.
  const uniqueItems = (() => {
    const seen = new Set<string>();
    const out: ProductSearchResult[] = [];
    for (const item of items) {
      const key = `${item.id}-${item.variant_id ?? "x"}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(item);
    }
    return out;
  })();
  const count = uniqueItems.length;
  const visibleCount = useVisibleCount();

  const go = useCallback(
    (dir: number) => {
      if (!count) return;
      setIndex((i) => (i + dir + count) % count);
    },
    [count]
  );

  useEffect(() => {
    if (count < 2 || paused) return;
    const id = window.setInterval(() => go(1), 4500);
    return () => window.clearInterval(id);
  }, [count, paused, go]);

  if (!count) {
    return (
      <div className="border border-dashed border-charcoal/20 bg-white/50 px-5 py-10 text-sm text-charcoal/60">
        No deals yet. Search live or collect products from Admin to fill this carousel.
      </div>
    );
  }

  const visible = Math.min(visibleCount, count);
  const slides = Array.from({ length: visible }, (_, offset) => {
    const item = uniqueItems[(index + offset) % count];
    return { item, key: `${item.id}-${item.variant_id ?? "x"}-slot${offset}` };
  });

  return (
    <div
      className="relative"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onTouchStart={(e) => {
        touchX.current = e.touches[0]?.clientX ?? null;
        setPaused(true);
      }}
      onTouchEnd={(e) => {
        const start = touchX.current;
        touchX.current = null;
        setPaused(false);
        if (start == null) return;
        const end = e.changedTouches[0]?.clientX;
        if (end == null) return;
        const delta = end - start;
        if (Math.abs(delta) < 40) return;
        go(delta < 0 ? 1 : -1);
      }}
    >
      <div
        className={`grid gap-3 sm:gap-4 ${
          visible === 1 ? "grid-cols-1" : visible === 2 ? "grid-cols-2" : "grid-cols-3"
        }`}
      >
        {slides.map(({ item, key }) => (
          <Link
            key={key}
            href={`/product/${item.id}${item.variant_id ? `?variant=${item.variant_id}` : ""}`}
            className="group relative overflow-hidden border border-charcoal/10 bg-white/80 transition active:border-signal hover:border-signal"
          >
            <div className="aspect-[4/3] bg-steel/25">
              {item.image_url ? (
                <LazyImage
                  src={item.image_url}
                  className="h-full w-full object-contain p-3 transition duration-500 group-hover:scale-[1.03]"
                />
              ) : (
                <div className="flex h-full items-center justify-center text-xs uppercase tracking-widest text-charcoal/30">
                  No image
                </div>
              )}
            </div>
            <div className="border-t border-charcoal/10 px-3 py-3 sm:px-4">
              <div className="text-[11px] font-medium uppercase tracking-[0.14em] text-charcoal/40">
                {item.brand || "Deal"}
                {item.discount_percent != null
                  ? ` · ${Math.round(Number(item.discount_percent))}% off`
                  : ""}
              </div>
              <div className="mt-1 line-clamp-2 font-display text-base leading-snug text-charcoal sm:text-lg">
                {item.name}
              </div>
              <div className="mt-2 font-display text-xl text-charcoal sm:text-2xl">
                {formatAud(
                  item.delivered_price_available
                    ? item.cheapest_delivered_aud
                    : item.cheapest_price_aud
                )}
              </div>
              {item.delivered_price_available && (
                <div className="mt-0.5 text-[11px] text-charcoal/45">
                  {item.delivered_is_estimated ? "est. delivered AU" : "delivered AU"}
                </div>
              )}
            </div>
          </Link>
        ))}
      </div>

      {count > 1 && (
        <div className="mt-4 flex items-center justify-between gap-3 sm:mt-5">
          <div className="flex max-w-[50%] gap-1 overflow-x-auto sm:max-w-none sm:gap-1.5">
            {uniqueItems.map((item, i) => (
              <button
                key={`dot-${i}-${item.id}-${item.variant_id ?? "x"}`}
                type="button"
                aria-label={`Show deal ${i + 1}`}
                onClick={() => setIndex(i)}
                className={`h-2 w-2 shrink-0 rounded-full transition sm:h-1.5 sm:w-6 sm:rounded-sm ${
                  i === index ? "bg-signal" : "bg-charcoal/15"
                }`}
              />
            ))}
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              type="button"
              onClick={() => go(-1)}
              className="min-h-10 min-w-10 border border-charcoal/15 px-3 text-sm text-charcoal/70 transition active:bg-steel/40"
              aria-label="Previous deals"
            >
              Prev
            </button>
            <button
              type="button"
              onClick={() => go(1)}
              className="min-h-10 min-w-10 border border-charcoal/15 px-3 text-sm text-charcoal/70 transition active:bg-steel/40"
              aria-label="Next deals"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
