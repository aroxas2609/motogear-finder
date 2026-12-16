import Link from "next/link";
import { LazyImage } from "@/components/LazyImage";
import { formatAud, ProductSearchResult } from "@/lib/api";

type Props = {
  product: ProductSearchResult;
};

export function ProductCard({ product }: Props) {
  const href = `/product/${product.id}${
    product.variant_id ? `?variant=${product.variant_id}` : ""
  }`;

  return (
    <article className="group grid grid-cols-[88px_1fr] gap-4 py-5 md:grid-cols-[112px_1fr_auto] md:items-center md:gap-6">
      <Link
        href={href}
        className="relative aspect-square overflow-hidden bg-steel/30"
        aria-label={product.name}
      >
        {product.image_url ? (
          <LazyImage
            src={product.image_url}
            className="h-full w-full object-contain p-1.5 transition duration-300 group-hover:scale-[1.02]"
          />
        ) : (
          <div className="h-full w-full bg-steel/20" aria-hidden />
        )}
      </Link>

      <div className="min-w-0">
        <div className="text-[11px] font-medium uppercase tracking-[0.16em] text-charcoal/40">
          {product.brand || "—"}
          {product.is_clearance ? " · Sale" : ""}
        </div>
        <Link
          href={href}
          className="mt-0.5 block font-display text-lg leading-snug text-charcoal md:text-xl"
        >
          {product.name}
        </Link>
        <div className="mt-1 text-sm text-charcoal/50">
          {product.offer_count} offer{product.offer_count === 1 ? "" : "s"}
          {product.size ? ` · ${product.size}` : ""}
          {product.colour ? ` · ${product.colour}` : ""}
        </div>
      </div>

      <div className="col-span-2 flex items-center justify-between gap-4 md:col-span-1 md:flex-col md:items-end md:text-right">
        <div>
          <div className="font-display text-2xl text-charcoal">
            {product.delivered_price_available
              ? formatAud(product.cheapest_delivered_aud)
              : formatAud(product.cheapest_price_aud)}
          </div>
          <div className="mt-0.5 text-xs text-charcoal/45">
            {product.delivered_price_available
              ? product.delivered_is_estimated
                ? "est. delivered AU"
                : "delivered AU"
              : "product price"}
          </div>
        </div>
        <Link
          href={href}
          className="text-sm font-medium text-charcoal/70 underline-offset-4 transition hover:text-signal hover:underline"
        >
          Compare
        </Link>
      </div>
    </article>
  );
}
