import Link from "next/link";

export const metadata = {
  title: "About",
};

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 md:px-6">
      <h1 className="font-display text-4xl md:text-5xl">How MotoGear Finder works</h1>
      <p className="mt-4 text-lg text-charcoal/70">
        Built for Australian riders who want one search across motorcycle gear retailers —
        prioritising the cheapest <em>total delivered</em> price when shipping is known.
      </p>

      <section className="mt-10 space-y-4 text-charcoal/80">
        <h2 className="font-display text-3xl">Two search modes</h2>
        <p>
          <strong>Database search</strong> returns previously collected listings immediately,
          including last-checked timestamps and stale warnings.
        </p>
        <p>
          <strong>Live price refresh</strong> updates supported retailer listings in the background
          without blocking the UI. Retailers that cannot be collected automatically still appear as
          search links.
        </p>
      </section>

      <section className="mt-10 space-y-4 text-charcoal/80">
        <h2 className="font-display text-3xl">Honest pricing</h2>
        <p>
          Total delivered price = product price (AUD) + shipping (AUD) + known import charges.
          Destination is Australia (mainland). For Australian shops we apply labelled shipping
          estimates when the listing does not include freight; international shipping stays unknown
          unless scraped. Import duties are never invented.
        </p>
        <p>
          Exchange rates come from the free Frankfurter/ECB feed and are cached locally. Stale rates
          are labelled when refresh fails.
        </p>
      </section>

      <section className="mt-10 space-y-4 text-charcoal/80">
        <h2 className="font-display text-3xl">Retailer coverage</h2>
        <p>
          Integrations are modular. Many Australian and international shops are search-link only
          because robots.txt, anti-bot protections, or missing public feeds prevent automated
          collection. We never bypass CAPTCHAs, login walls, or access restrictions.
        </p>
        <p>
          Sportsbikeshop has a sitemap + JSON-LD collector that respects robots.txt (search paths
          are not crawled). Status only becomes <em>working</em> after a successful collection job.
        </p>
      </section>

      <section className="mt-10 space-y-4 text-charcoal/80">
        <h2 className="font-display text-3xl">Marketplaces</h2>
        <p>
          eBay, Amazon, Gumtree, and Facebook Marketplace are available as search links by default.
          Used helmet listings include a safety warning about unknown impact history.
        </p>
      </section>

      <section id="affiliates" className="mt-10 space-y-4 text-charcoal/80">
        <h2 className="font-display text-3xl">Affiliate disclosure</h2>
        <p>
          MotoGear Finder may earn a commission when you buy through links on this site, at no
          extra cost to you. Retailer prices are not increased because of affiliate tracking.
        </p>
        <p>
          &quot;View Deal&quot; and shop search links can include affiliate parameters once you
          configure program IDs in the backend environment (Amazon tag, eBay campaign ID, or
          per-retailer link templates). Until those are set, links open the retailer normally.
        </p>
      </section>

      <Link
        href="/search"
        className="mt-10 inline-block bg-signal px-4 py-2.5 text-sm font-semibold text-white hover:bg-signal-dark"
      >
        Start searching
      </Link>
    </div>
  );
}
