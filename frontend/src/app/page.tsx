import Link from "next/link";
import { DealsCarousel } from "@/components/DealsCarousel";
import { SearchBar } from "@/components/SearchBar";
import { api, ProductSearchResult } from "@/lib/api";

const categories = [
  { label: "Helmets", q: "motorcycle helmet" },
  { label: "Boots", q: "motorcycle boots" },
  { label: "Gloves", q: "motorcycle gloves" },
  { label: "Jackets", q: "motorcycle jacket" },
  { label: "Pants", q: "motorcycle pants" },
  { label: "Protection", q: "motorcycle armour" },
];

const popularBrands = [
  { label: "Arai", q: "Arai" },
  { label: "Shoei", q: "Shoei" },
  { label: "Alpinestars", q: "Alpinestars" },
  { label: "Dainese", q: "Dainese" },
  { label: "Ixon", q: "Ixon" },
  { label: "Rev'It", q: "Revit" },
  { label: "RST", q: "RST" },
  { label: "Sidi", q: "Sidi" },
  { label: "Gaerne", q: "Gaerne" },
  { label: "Fox", q: "Fox" },
  { label: "Richa", q: "Richa" },
  { label: "Five", q: "Five" },
];

export default async function HomePage() {
  let retailers: Awaited<ReturnType<typeof api.retailers>> = [];
  let carouselItems: ProductSearchResult[] = [];
  let apiDown = false;

  try {
    const [retailerList, deals] = await Promise.all([
      api.retailers(),
      api.deals({ page_size: "12" }),
    ]);
    retailers = retailerList;
    carouselItems = deals.items;
    // Fall back to popular low-priced / clearance gear when deals are thin.
    if (carouselItems.length < 3) {
      const popular = await api.search({
        sort: "lowest_price",
        clearance: "true",
        page_size: "12",
      });
      const seen = new Set(carouselItems.map((i) => `${i.id}-${i.variant_id}`));
      for (const item of popular.items) {
        const key = `${item.id}-${item.variant_id}`;
        if (seen.has(key)) continue;
        carouselItems.push(item);
        seen.add(key);
        if (carouselItems.length >= 12) break;
      }
    }
    if (carouselItems.length < 3) {
      const recent = await api.search({ sort: "recent", page_size: "12" });
      const seen = new Set(carouselItems.map((i) => `${i.id}-${i.variant_id}`));
      for (const item of recent.items) {
        const key = `${item.id}-${item.variant_id}`;
        if (seen.has(key)) continue;
        carouselItems.push(item);
        if (carouselItems.length >= 12) break;
      }
    }
  } catch {
    apiDown = true;
  }

  const working = retailers.filter((r) => r.status === "working" || r.status === "limited");
  const searchLinkOnly = retailers.filter((r) => r.status === "search_link_only");
  const retailersForDisplay = [...retailers].sort((a, b) => {
    const rank = (s: string) =>
      s === "working" ? 0 : s === "limited" ? 1 : s === "search_link_only" ? 2 : 3;
    return rank(a.status) - rank(b.status) || a.name.localeCompare(b.name);
  });

  return (
    <div>
      <section className="relative overflow-hidden">
        <div
          className="absolute inset-0 -z-10 bg-[url('data:image/svg+xml,%3Csvg width=%2760%27 height=%2760%27 viewBox=%270 0 60 60%27 xmlns=%27http://www.w3.org/2000/svg%27%3E%3Cg fill=%27none%27 fill-rule=%27evenodd%27%3E%3Cg fill=%27%231c1f24%27 fill-opacity=%270.04%27%3E%3Cpath d=%27M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z%27/%3E%3C/g%3E%3C/g%3E%3C/svg%3E')]"
          aria-hidden
        />
        <div className="mx-auto max-w-6xl px-4 pb-16 pt-14 md:px-6 md:pb-24 md:pt-20">
          <p className="animate-rise font-display text-5xl leading-none tracking-tight text-charcoal md:text-7xl lg:text-8xl">
            MotoGear <span className="text-signal">Finder</span>
          </p>
          <div className="hero-rule mt-4 h-1 w-24 bg-signal" />
          <p className="animate-rise-delay mt-5 max-w-xl text-lg text-charcoal/70 md:text-xl">
            One search. Every shop. The real price to your door.
          </p>
          <div className="animate-rise-delay mt-8 max-w-3xl">
            <SearchBar large />
          </div>
          {apiDown && (
            <p className="mt-4 text-sm text-signal">
              Backend API is offline. Start the FastAPI server on port 8000 to enable search.
            </p>
          )}
        </div>
      </section>

      <section className="border-y border-charcoal/10 bg-white/60">
        <div className="mx-auto max-w-6xl px-4 py-12 md:px-6">
          <h2 className="font-display text-3xl text-charcoal md:text-4xl">Shop by category</h2>
          <p className="mt-2 max-w-xl text-charcoal/60">
            Jump into popular motorcycle gear categories.
          </p>
          <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-6">
            {categories.map((cat) => (
              <Link
                key={cat.label}
                href={`/search?q=${encodeURIComponent(cat.q)}`}
                className="border border-charcoal/10 bg-paper px-3 py-5 text-center font-display text-xl transition hover:border-signal hover:text-signal"
              >
                {cat.label}
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-14 md:px-6">
        <h2 className="font-display text-3xl text-charcoal md:text-4xl">Shop by popular brands</h2>
        <p className="mt-2 max-w-xl text-charcoal/60">
          Compare prices across shops for the brands riders search most.
        </p>
        <div className="mt-8 flex flex-wrap gap-x-1 gap-y-3 border-y border-charcoal/10 py-6">
          {popularBrands.map((brand, i) => (
            <span key={brand.label} className="inline-flex items-center">
              {i > 0 && (
                <span className="mx-2 text-charcoal/20 sm:mx-3" aria-hidden>
                  /
                </span>
              )}
              <Link
                href={`/search?q=${encodeURIComponent(brand.q)}`}
                className="font-display text-xl text-charcoal transition hover:text-signal md:text-2xl"
              >
                {brand.label}
              </Link>
            </span>
          ))}
        </div>
      </section>

      <section className="border-t border-charcoal/10 bg-white/40">
        <div className="mx-auto max-w-6xl px-4 py-14 md:px-6">
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="font-display text-3xl text-charcoal md:text-4xl">Hot deals</h2>
            <p className="mt-2 text-charcoal/60">
              Best discounts and popular gear — rotating picks from live prices.
            </p>
          </div>
          <Link href="/deals" className="hidden text-sm font-semibold text-signal md:inline">
            View all deals
          </Link>
        </div>
        <div className="mt-8">
          <DealsCarousel items={carouselItems} />
        </div>
        <Link href="/deals" className="mt-6 inline-block text-sm font-semibold text-signal md:hidden">
          View all deals
        </Link>
        </div>
      </section>

      <section className="border-t border-charcoal/10 bg-charcoal text-paper">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 md:grid-cols-2 md:px-6">
          <div>
            <h2 className="font-display text-3xl md:text-4xl">How price comparison works</h2>
            <p className="mt-3 text-paper/70">
              We search a local product database first for instant results, then let you refresh
              prices from retailers that support permitted collection. When shipping or import
              costs are unknown, we never invent them.
            </p>
            <Link
              href="/about"
              className="mt-6 inline-block bg-signal px-4 py-2.5 text-sm font-semibold text-white hover:bg-signal-dark"
            >
              Learn more
            </Link>
          </div>
          <div>
            <h3 className="font-display text-2xl">Supported retailers</h3>
            <p className="mt-2 text-sm text-paper/60">
              {working.length} with collection adapters tested or limited · {searchLinkOnly.length}{" "}
              search-link only
            </p>
            <ul className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {retailersForDisplay.slice(0, 10).map((r) => (
                <li
                  key={r.slug}
                  className="flex items-center justify-between border border-white/10 px-3 py-2 text-sm"
                >
                  <span>{r.name}</span>
                  <span className="text-xs uppercase tracking-wide text-paper/50">
                    {r.status.replaceAll("_", " ")}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
