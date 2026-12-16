export function ProductCardSkeleton() {
  return (
    <article
      className="grid grid-cols-[88px_1fr] gap-4 py-5 md:grid-cols-[112px_1fr_auto] md:items-center md:gap-6"
      aria-hidden
    >
      <div className="aspect-square animate-pulse bg-steel/35" />
      <div className="min-w-0 space-y-2.5">
        <div className="h-2.5 w-16 animate-pulse bg-steel/40" />
        <div className="h-5 w-3/4 max-w-sm animate-pulse bg-steel/35" />
        <div className="h-3.5 w-28 animate-pulse bg-steel/30" />
      </div>
      <div className="col-span-2 flex items-center justify-between md:col-span-1 md:flex-col md:items-end">
        <div className="h-7 w-20 animate-pulse bg-steel/35" />
        <div className="h-3.5 w-14 animate-pulse bg-steel/30" />
      </div>
    </article>
  );
}

export function ProductCardSkeletonList({ count = 6 }: { count?: number }) {
  return (
    <div className="divide-y divide-charcoal/10 border-y border-charcoal/10">
      {Array.from({ length: count }, (_, i) => (
        <ProductCardSkeleton key={i} />
      ))}
    </div>
  );
}
