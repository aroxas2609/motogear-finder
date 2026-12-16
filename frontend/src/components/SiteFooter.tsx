import Link from "next/link";
import { AffiliateDisclosure } from "@/components/AffiliateDisclosure";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-charcoal/10 bg-charcoal text-paper">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 md:px-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div>
            <div className="font-display text-2xl">
              MotoGear <span className="text-signal">Finder</span>
            </div>
            <p className="mt-2 max-w-md text-sm text-paper/70">
              Search once. Compare prices everywhere. Buy for less. Prices prioritise total
              delivered cost to Australia when shipping is known.
            </p>
          </div>
          <div className="flex flex-wrap gap-5 text-sm text-paper/70">
            <Link href="/about" className="hover:text-signal">
              How it works
            </Link>
            <Link href="/about#affiliates" className="hover:text-signal">
              Affiliate disclosure
            </Link>
            <Link href="/deals" className="hover:text-signal">
              Best deals
            </Link>
            <Link href="/admin" className="hover:text-signal">
              Admin
            </Link>
          </div>
        </div>
        <div className="border-t border-paper/10 pt-4 text-paper/55 [&_a]:text-paper/70 [&_a:hover]:text-signal [&_p]:text-paper/55">
          <AffiliateDisclosure compact />
        </div>
      </div>
    </footer>
  );
}
