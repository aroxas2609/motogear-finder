"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const links = [
  { href: "/search", label: "Search" },
  { href: "/deals", label: "Best Deals" },
  { href: "/saved", label: "Saved" },
  { href: "/alerts", label: "Alerts" },
  { href: "/about", label: "About" },
];

export function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [open]);

  return (
    <header className="sticky top-0 z-40 border-b border-charcoal/10 bg-paper/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 md:px-6">
        <Link href="/" className="min-w-0 shrink">
          <span className="font-display text-2xl tracking-tight text-charcoal md:text-3xl">
            MotoGear
          </span>{" "}
          <span className="font-display text-2xl tracking-tight text-signal md:text-3xl">
            Finder
          </span>
        </Link>

        <nav className="hidden items-center gap-6 md:flex">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={`text-sm font-medium transition ${
                pathname.startsWith(link.href)
                  ? "text-signal"
                  : "text-charcoal/70 hover:text-charcoal"
              }`}
            >
              {link.label}
            </Link>
          ))}
          <Link
            href="/admin"
            className="text-sm font-medium text-charcoal/50 hover:text-charcoal"
          >
            Admin
          </Link>
        </nav>

        <button
          type="button"
          className="inline-flex min-h-11 min-w-11 items-center justify-center border border-charcoal/15 px-3 text-sm font-medium md:hidden"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-label={open ? "Close menu" : "Open menu"}
        >
          {open ? "Close" : "Menu"}
        </button>
      </div>

      {open && (
        <div className="fixed inset-x-0 top-[57px] bottom-0 z-50 overflow-y-auto border-t border-charcoal/10 bg-paper px-4 py-4 md:hidden">
          <nav className="mx-auto flex max-w-6xl flex-col gap-1">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className={`min-h-12 px-2 py-3 text-base font-medium ${
                  pathname.startsWith(link.href) ? "text-signal" : "text-charcoal"
                }`}
              >
                {link.label}
              </Link>
            ))}
            <Link
              href="/admin"
              onClick={() => setOpen(false)}
              className="min-h-12 px-2 py-3 text-base text-charcoal/60"
            >
              Admin
            </Link>
          </nav>
        </div>
      )}
    </header>
  );
}
