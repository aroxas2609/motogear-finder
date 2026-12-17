"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AffiliateDisclosure } from "@/components/AffiliateDisclosure";
import { LazyImage } from "@/components/LazyImage";
import { OutboundLink } from "@/components/OutboundLink";
import { api, formatAud, formatWhen, ListingOffer, ProductDetail } from "@/lib/api";
import { getClientKey } from "@/lib/clientKey";

function OfferRow({
  offer,
  highlight,
}: {
  offer: ListingOffer;
  highlight?: boolean;
}) {
  return (
    <div
      className={`grid gap-3 border-b border-charcoal/10 py-4 md:grid-cols-[1.2fr_1fr_1fr_auto] ${
        highlight ? "bg-signal/5" : ""
      }`}
    >
      <div>
        <div className="font-semibold text-charcoal">{offer.retailer_name}</div>
        <div className="text-xs uppercase tracking-wide text-charcoal/45">
          {offer.retailer_region}
          {offer.is_marketplace ? " · marketplace" : ""}
          {highlight ? " · cheapest delivered" : ""}
        </div>
        <div className="mt-1 text-sm text-charcoal/60">
          {offer.colour ? <span className="capitalize">{offer.colour}</span> : null}
          {offer.colour && offer.size ? " · " : null}
          {offer.size ? `Size ${offer.size}` : null}
          {(offer.colour || offer.size) && " · "}
          <span className="capitalize">{offer.condition}</span>
        </div>
      </div>
      <div className="text-sm">
        <div>Product: {formatAud(offer.price_aud)}</div>
        <div>
          Shipping to {offer.ship_to || "Australia"}:{" "}
          {offer.shipping_known ? (
            <>
              {formatAud(offer.shipping_cost_aud)}
              {offer.shipping_estimated ? " (est.)" : ""}
            </>
          ) : (
            "Unknown"
          )}
        </div>
        <div className="font-semibold">
          Total:{" "}
          {offer.delivered_price_available
            ? formatAud(offer.total_delivered_aud)
            : "Total delivered price unavailable"}
          {offer.delivered_price_available && offer.shipping_estimated
            ? " est."
            : ""}
        </div>
        {offer.shipping_note && (
          <div className="mt-1 text-xs text-charcoal/45">{offer.shipping_note}</div>
        )}
      </div>
      <div className="text-sm text-charcoal/60">
        <div>{offer.in_stock === true ? "In stock" : offer.in_stock === false ? "Out of stock" : "Stock unknown"}</div>
        <div>Checked {formatWhen(offer.last_checked_at)}</div>
        {offer.is_stale && <div className="text-signal">Possibly outdated</div>}
      </div>
      <div className="flex items-start">
        <OutboundLink
          href={offer.product_url}
          affiliate={Boolean(offer.is_affiliate)}
          className="inline-flex min-h-11 w-full items-center justify-center bg-charcoal px-4 py-2.5 text-sm font-semibold text-white hover:bg-charcoal/90 md:w-auto"
        >
          View Deal
        </OutboundLink>
      </div>
    </div>
  );
}

function ProductPageInner() {
  const params = useParams<{ id: string }>();
  const search = useSearchParams();
  const productId = Number(params.id);
  const variantParam = search.get("variant");
  const [detail, setDetail] = useState<ProductDetail | null>(null);
  const [variantId, setVariantId] = useState<number | undefined>(
    variantParam ? Number(variantParam) : undefined
  );
  const [error, setError] = useState<string | null>(null);
  const [refreshMsg, setRefreshMsg] = useState<string | null>(null);
  const [historyRange, setHistoryRange] = useState("30d");
  const [history, setHistory] = useState<{
    lowest: string | number | null;
    highest: string | number | null;
    current: string | number | null;
    points: Array<{ recorded_at: string; price_aud: string | number | null }>;
  } | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const data = await api.product(productId, variantId);
        if (!cancelled) {
          setDetail(data);
          setError(null);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load");
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [productId, variantId]);

  useEffect(() => {
    if (!variantId && !detail?.variants[0]) return;
    const vid = variantId || detail?.variants[0]?.id;
    if (!vid) return;
    api
      .history({ variant_id: vid, range: historyRange })
      .then(setHistory)
      .catch(() => setHistory(null));
  }, [variantId, detail, historyRange]);

  const chartData = useMemo(
    () =>
      (history?.points || []).map((p) => ({
        date: new Date(p.recorded_at).toLocaleDateString("en-AU"),
        price: p.price_aud == null ? null : Number(p.price_aud),
      })),
    [history]
  );

  async function refreshPrices() {
    setRefreshMsg("Refreshing supported listings…");
    try {
      const job = await api.refreshPrices({ product_id: productId });
      setRefreshMsg(
        `Refresh finished: ${job.items_collected} listing(s) updated. Status: ${job.status}`
      );
      const data = await api.product(productId, variantId);
      setDetail(data);
    } catch (e) {
      setRefreshMsg(e instanceof Error ? e.message : "Refresh failed");
    }
  }

  async function saveProduct() {
    await api.saved.add({
      client_key: getClientKey(),
      product_id: productId,
      variant_id: variantId,
    });
    setRefreshMsg("Saved to your watchlist.");
  }

  async function createAlert() {
    const target = window.prompt("Notify me when price drops below (AUD):", "500");
    if (!target) return;
    await api.alerts.add({
      client_key: getClientKey(),
      product_id: productId,
      variant_id: variantId,
      target_price_aud: target,
      use_delivered_price: true,
      label: detail?.name,
    });
    setRefreshMsg("Price alert created. Check Alerts while the app is open.");
  }

  if (error) {
    return <div className="mx-auto max-w-6xl px-4 py-10 text-signal">{error}</div>;
  }
  if (!detail) {
    return <div className="mx-auto max-w-6xl px-4 py-10 text-charcoal/60">Loading product…</div>;
  }

  const highlightId = detail.cheapest_delivered?.id;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 md:px-6">
      <Link href="/search" className="text-sm text-charcoal/50 hover:text-signal">
        ← Back to search
      </Link>

      <div className="mt-4 grid gap-8 md:grid-cols-[280px_1fr]">
        <div className="aspect-square bg-steel/30">
          {detail.image_url ? (
            <LazyImage
              src={detail.image_url}
              className="h-full w-full object-contain p-4"
            />
          ) : (
            <div className="h-full w-full bg-steel/20" aria-hidden />
          )}
        </div>
        <div>
          <div className="text-xs font-semibold uppercase tracking-[0.16em] text-charcoal/45">
            {detail.brand} {detail.category ? `· ${detail.category}` : ""}
          </div>
          <h1 className="mt-2 font-display text-4xl leading-none text-charcoal md:text-5xl">
            {detail.name}
          </h1>
          {detail.model && <p className="mt-2 text-charcoal/60">Model {detail.model}</p>}

          <div className="mt-6 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={refreshPrices}
              className="bg-signal px-3 py-2 text-sm font-semibold text-white hover:bg-signal-dark"
            >
              Refresh Prices
            </button>
            <button
              type="button"
              onClick={saveProduct}
              className="border border-charcoal/20 bg-white px-3 py-2 text-sm font-semibold"
            >
              Save Product
            </button>
            <button
              type="button"
              onClick={createAlert}
              className="border border-charcoal/20 bg-white px-3 py-2 text-sm font-semibold"
            >
              Set Alert
            </button>
          </div>
          {refreshMsg && <p className="mt-3 text-sm text-charcoal/60">{refreshMsg}</p>}

          <div className="mt-6 grid gap-3 sm:grid-cols-3">
            <Stat
              label="Cheapest delivered"
              value={
                detail.cheapest_delivered
                  ? formatAud(detail.cheapest_delivered.total_delivered_aud)
                  : "Unavailable"
              }
              note={detail.cheapest_delivered?.retailer_name}
            />
            <Stat
              label="Cheapest Australian"
              value={
                detail.cheapest_australian
                  ? formatAud(
                      detail.cheapest_australian.total_delivered_aud ??
                        detail.cheapest_australian.price_aud
                    )
                  : "—"
              }
              note={detail.cheapest_australian?.retailer_name}
            />
            <Stat
              label="Cheapest international"
              value={
                detail.cheapest_international
                  ? formatAud(
                      detail.cheapest_international.total_delivered_aud ??
                        detail.cheapest_international.price_aud
                    )
                  : "—"
              }
              note={detail.cheapest_international?.retailer_name}
            />
          </div>
        </div>
      </div>

      {detail.variants.length > 0 && (
        <div className="mt-10">
          <h2 className="font-display text-2xl">Variants</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {detail.variants.map((v) => (
              <button
                key={v.id}
                type="button"
                onClick={() => setVariantId(v.id)}
                className={`border px-3 py-2 text-sm ${
                  variantId === v.id || (!variantId && v.id === detail.variants[0].id)
                    ? "border-signal bg-signal/10"
                    : "border-charcoal/15 bg-white"
                }`}
              >
                {[v.size, v.colour, v.condition].filter(Boolean).join(" · ") || `Variant ${v.id}`}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="mt-10">
        <h2 className="font-display text-3xl">Retailer offers</h2>
        <p className="mt-1 text-sm text-charcoal/55">
          Ship-to: Australia (mainland). AU shop shipping may be estimated; international freight
          stays unknown unless the retailer lists it. Import charges are never invented.
        </p>
        <div className="mt-4">
          {detail.offers.length === 0 ? (
            <p className="text-charcoal/60">No collected retailer offers for this product yet.</p>
          ) : (
            detail.offers.map((offer) => (
              <OfferRow key={offer.id} offer={offer} highlight={offer.id === highlightId} />
            ))
          )}
        </div>
      </div>

      <div className="mt-10">
        <h2 className="font-display text-3xl">Marketplace listings</h2>
        {detail.safety_warning && (
          <div className="mt-3 border border-signal/40 bg-signal/5 px-4 py-3 text-sm text-charcoal">
            {detail.safety_warning}
          </div>
        )}
        <div className="mt-4">
          {detail.marketplace_offers.length === 0 ? (
            <p className="text-charcoal/60">
              No collected marketplace offers. Use search links below for eBay, Amazon, Gumtree, or
              Facebook Marketplace.
            </p>
          ) : (
            detail.marketplace_offers.map((offer) => <OfferRow key={offer.id} offer={offer} />)
          )}
        </div>
      </div>

      <div className="mt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="font-display text-3xl">Price history</h2>
          <div className="flex gap-2">
            {["7d", "30d", "90d", "all"].map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setHistoryRange(r)}
                className={`px-2 py-1 text-xs uppercase ${
                  historyRange === r ? "bg-charcoal text-white" : "border border-charcoal/15"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>
        {history && (
          <div className="mt-3 flex flex-wrap gap-4 text-sm text-charcoal/60">
            <span>Low {formatAud(history.lowest)}</span>
            <span>High {formatAud(history.highest)}</span>
            <span>Current {formatAud(history.current)}</span>
          </div>
        )}
        <div className="mt-4 h-64 border border-charcoal/10 bg-white/70 p-2">
          {chartData.length === 0 ? (
            <div className="flex h-full items-center justify-center text-sm text-charcoal/45">
              No historical prices recorded yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e6e4df" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="price"
                  stroke="#ff5a1f"
                  fill="rgba(255,90,31,0.15)"
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="mt-8">
        <AffiliateDisclosure text={detail.affiliate_disclosure} compact />
      </div>

      <div className="mt-10">
        <h2 className="font-display text-2xl">Search other retailers</h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {detail.search_links.map((link) => (
            <li key={link.retailer_slug}>
              <OutboundLink
                href={link.url}
                affiliate={Boolean(link.is_affiliate)}
                className="block border border-charcoal/10 bg-white px-3 py-2 text-sm hover:border-signal"
              >
                {link.retailer_name}
              </OutboundLink>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className="border border-charcoal/10 bg-white px-3 py-3">
      <div className="text-xs uppercase tracking-wide text-charcoal/45">{label}</div>
      <div className="font-display text-2xl">{value}</div>
      {note && <div className="text-xs text-charcoal/50">{note}</div>}
    </div>
  );
}

export default function ProductPage() {
  return (
    <Suspense fallback={<div className="p-8">Loading…</div>}>
      <ProductPageInner />
    </Suspense>
  );
}
