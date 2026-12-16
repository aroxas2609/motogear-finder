"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { AffiliateDisclosure } from "@/components/AffiliateDisclosure";
import { FiltersPanel } from "@/components/FiltersPanel";
import { OutboundLink } from "@/components/OutboundLink";
import { ProductCard } from "@/components/ProductCard";
import { ProductCardSkeletonList } from "@/components/ProductCardSkeleton";
import { SearchBar } from "@/components/SearchBar";
import { api, ProductSearchResult } from "@/lib/api";

const SORT_OPTIONS = [
  { value: "relevance", label: "Relevance" },
  { value: "lowest_price", label: "Lowest price" },
  { value: "lowest_delivered", label: "Lowest delivered" },
  { value: "highest_discount", label: "Biggest discount" },
  { value: "recent", label: "Recently updated" },
  { value: "name", label: "Name A–Z" },
];

const INITIAL_VISIBLE = 20;
const LOAD_MORE_STEP = 20;
const LIVE_ITEMS_PER_SHOP = 20;

type ResultsState = {
  items: ProductSearchResult[];
  total: number;
  pages: number;
  page: number;
};

function SearchPageInner() {
  const params = useSearchParams();
  const router = useRouter();
  const q = params.get("q") || "";
  const mode = params.get("mode") || "live";
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [shopsOpen, setShopsOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<ResultsState | null>(null);
  const [visibleCount, setVisibleCount] = useState(INITIAL_VISIBLE);
  const [fromCache, setFromCache] = useState(false);
  const [searchLinks, setSearchLinks] = useState<
    Array<{
      retailer_name: string;
      url: string;
      status: string;
      is_marketplace?: boolean;
      is_affiliate?: boolean;
    }>
  >([]);
  const pollRef = useRef<number | null>(null);
  const liveJobRef = useRef<number | null>(null);
  const sortRef = useRef("relevance");
  const loadMoreRef = useRef<HTMLDivElement | null>(null);

  const values = {
    sort: params.get("sort") || (mode === "live" ? "relevance" : "lowest_price"),
    brand: params.get("brand") || "",
    category: params.get("category") || "",
    size: params.get("size") || "",
    colour: params.get("colour") || "",
    condition: params.get("condition") || "",
    region: params.get("region") || "",
    min_price: params.get("min_price") || "",
    max_price: params.get("max_price") || "",
    in_stock: params.get("in_stock") || "",
    clearance: params.get("clearance") || "",
    page: params.get("page") || "1",
    page_size: "80",
  };
  sortRef.current = values.sort;

  const onChange = useCallback(
    (key: string, value: string) => {
      const next = new URLSearchParams(params.toString());
      if (!value) next.delete(key);
      else next.set(key, value);
      if (key !== "page") next.delete("page");
      router.push(`/search?${next.toString()}`);
    },
    [params, router]
  );

  // Reset window when the query/mode changes.
  useEffect(() => {
    setVisibleCount(INITIAL_VISIBLE);
  }, [q, mode]);

  // Live scrape only when query / mode changes — not on sort.
  useEffect(() => {
    let cancelled = false;

    async function runCacheSearch() {
      setLoading(true);
      setRefreshing(false);
      setFromCache(true);
      setError(null);
      liveJobRef.current = null;
      try {
        const data = await api.search({ q, ...values });
        if (!cancelled) setResults(data);
        if (q) {
          const links = await api.searchLinks(q);
          if (!cancelled) setSearchLinks(links);
        } else if (!cancelled) {
          setSearchLinks([]);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Search failed");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    async function runLiveSearch() {
      if (!q.trim()) return runCacheSearch();

      setError(null);
      setFromCache(true);
      setRefreshing(true);
      setLoading(true);
      setSearchLinks([]);

      try {
        // Parallel: cheap cache GET + live start (also returns cache).
        const cachePromise = api.search({ q, ...values }).catch(() => null);
        const startedPromise = api.liveSearchStart(
          q.trim(),
          LIVE_ITEMS_PER_SHOP,
          sortRef.current
        );

        const cached = await cachePromise;
        if (cancelled) return;
        if (cached?.items?.length) {
          setResults(cached);
          setLoading(false);
          setFromCache(true);
        } else {
          setResults(null);
        }

        const started = await startedPromise;
        if (cancelled) return;
        liveJobRef.current = started.id;

        if (started.cached_results?.items?.length) {
          setResults(started.cached_results);
          setLoading(false);
          setFromCache(true);
        } else if (started.cached_results && !cached?.items?.length) {
          setResults(started.cached_results);
        }
        if (started.search_links?.length) {
          setSearchLinks(started.search_links);
        }

        const poll = async () => {
          const status = await api.liveSearchStatus(started.id, sortRef.current);
          if (cancelled) return;

          if (status.search_links?.length) {
            setSearchLinks(status.search_links);
          }
          if (status.results?.items?.length) {
            setResults(status.results);
            setLoading(false);
            if ((status.items_collected || 0) > 0 || status.status === "completed") {
              setFromCache(false);
            }
          }

          if (status.status === "completed" || status.status === "failed") {
            if (status.status === "failed") {
              setError(status.error_message || "Search failed");
            } else if (status.results) {
              setResults(status.results);
              setFromCache(false);
            }
            setLoading(false);
            setRefreshing(false);
            if (pollRef.current) window.clearInterval(pollRef.current);
            pollRef.current = null;
          }
        };

        await poll();
        pollRef.current = window.setInterval(poll, 1200);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Search failed");
          setLoading(false);
          setRefreshing(false);
        }
      }
    }

    if (pollRef.current) {
      window.clearInterval(pollRef.current);
      pollRef.current = null;
    }

    if (mode === "cache") runCacheSearch();
    else runLiveSearch();

    return () => {
      cancelled = true;
      if (pollRef.current) {
        window.clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, mode]);

  // Sort / filters: re-query cached index without re-scraping.
  useEffect(() => {
    let cancelled = false;

    async function applySortAndFilters() {
      if (!q.trim() && mode === "live") return;
      if (mode === "live" && pollRef.current) return;

      try {
        const data = await api.search({ q, ...values });
        if (!cancelled) {
          setResults(data);
          setVisibleCount(INITIAL_VISIBLE);
        }
      } catch {
        /* keep current results */
      }
    }

    applySortAndFilters();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    values.sort,
    values.brand,
    values.category,
    values.size,
    values.colour,
    values.condition,
    values.region,
    values.min_price,
    values.max_price,
    values.in_stock,
    values.clearance,
    values.page,
  ]);

  const allItems = results?.items ?? [];
  const visibleItems = allItems.slice(0, visibleCount);
  const hasMore = visibleCount < allItems.length;
  const hasItems = allItems.length > 0;
  const showSkeletons = loading && !hasItems;

  // Infinite scroll: reveal more rows as the user nears the bottom.
  useEffect(() => {
    const node = loadMoreRef.current;
    if (!node || !hasMore) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setVisibleCount((n) => Math.min(n + LOAD_MORE_STEP, allItems.length));
        }
      },
      { rootMargin: "240px 0px" }
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasMore, allItems.length, visibleCount]);

  const statusLabel = (() => {
    if (refreshing && hasItems) {
      return fromCache
        ? `${results!.total} cached · updating from shops…`
        : `${results!.total} result${results!.total === 1 ? "" : "s"} · updating…`;
    }
    if (refreshing && !hasItems) return "Checking shops…";
    if (hasItems) {
      const shown = Math.min(visibleCount, results!.total);
      return `Showing ${shown} of ${results!.total}${
        fromCache && mode === "live" ? " · cached" : ""
      }`;
    }
    return null;
  })();

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 md:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="min-w-0 break-words font-display text-3xl text-charcoal md:text-4xl">
          {q.trim() ? q.trim() : "Search"}
        </h1>
        <div className="flex gap-1 text-xs">
          <button
            type="button"
            onClick={() => onChange("mode", "live")}
            className={`px-2.5 py-1 ${
              mode !== "cache" ? "text-signal" : "text-charcoal/45 hover:text-charcoal"
            }`}
          >
            Live
          </button>
          <span className="text-charcoal/25">/</span>
          <button
            type="button"
            onClick={() => onChange("mode", "cache")}
            className={`px-2.5 py-1 ${
              mode === "cache" ? "text-charcoal" : "text-charcoal/45 hover:text-charcoal"
            }`}
          >
            Cached
          </button>
        </div>
      </div>

      <div className="mt-5 max-w-2xl">
        <SearchBar initialQuery={q} />
      </div>

      <div className="mt-8 grid gap-8 md:grid-cols-[200px_1fr]">
        <FiltersPanel
          values={values}
          onChange={onChange}
          open={filtersOpen}
          onToggle={() => setFiltersOpen((v) => !v)}
        />

        <div>
          {showSkeletons && (
            <div>
              <div className="mb-3 flex items-center gap-2 text-xs text-charcoal/45">
                <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-signal/80" />
                Checking shops…
              </div>
              <ProductCardSkeletonList count={6} />
            </div>
          )}

          {error && <p className="py-8 text-sm text-signal">{error}</p>}

          {!loading && !refreshing && !error && results && results.total === 0 && (
            <p className="py-16 text-charcoal/55">
              No matches{q.trim() ? ` for “${q.trim()}”` : ""}.
              {mode === "live" ? " Try the shop links below." : ""}
            </p>
          )}

          {hasItems && (
            <>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs text-charcoal/45">
                  {statusLabel}
                  {refreshing && (
                    <span className="ml-2 inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-signal align-middle" />
                  )}
                </span>
                <label className="flex items-center gap-2 text-sm text-charcoal/70">
                  <span className="text-xs uppercase tracking-wide text-charcoal/40">
                    Sort
                  </span>
                  <select
                    value={values.sort}
                    onChange={(e) => onChange("sort", e.target.value)}
                    className="border-0 border-b border-charcoal/20 bg-transparent py-1 text-sm text-charcoal focus:border-signal focus:outline-none"
                    aria-label="Sort results"
                  >
                    {SORT_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="divide-y divide-charcoal/10 border-y border-charcoal/10">
                {visibleItems.map((item) => (
                  <ProductCard key={`${item.id}-${item.variant_id}`} product={item} />
                ))}
              </div>

              {(hasMore || refreshing) && (
                <div ref={loadMoreRef} className="pt-4">
                  {hasMore ? (
                    <button
                      type="button"
                      onClick={() =>
                        setVisibleCount((n) => Math.min(n + LOAD_MORE_STEP, allItems.length))
                      }
                      className="w-full py-3 text-sm text-charcoal/55 transition hover:text-charcoal"
                    >
                      Show more ({allItems.length - visibleCount} left)
                    </button>
                  ) : (
                    <ProductCardSkeletonList count={2} />
                  )}
                </div>
              )}
            </>
          )}

          {searchLinks.length > 0 && (
            <div className="mt-10 border-t border-charcoal/10 pt-4">
              <button
                type="button"
                onClick={() => setShopsOpen((v) => !v)}
                className="text-sm text-charcoal/50 transition hover:text-charcoal"
              >
                {shopsOpen ? "Hide shop links" : "Open on other shops"}
              </button>
              {shopsOpen && (
                <>
                  <ul className="mt-3 columns-1 gap-x-8 sm:columns-2">
                    {searchLinks.map((link) => (
                      <li key={link.url} className="mb-1.5 break-inside-avoid">
                        <OutboundLink
                          href={link.url}
                          affiliate={Boolean(link.is_affiliate)}
                          className="text-sm text-charcoal/70 underline-offset-2 hover:text-signal hover:underline"
                        >
                          {link.retailer_name}
                        </OutboundLink>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-4">
                    <AffiliateDisclosure compact />
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-charcoal/45">Loading…</div>}>
      <SearchPageInner />
    </Suspense>
  );
}
