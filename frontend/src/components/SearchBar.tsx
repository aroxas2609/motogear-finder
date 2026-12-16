"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

type Props = {
  initialQuery?: string;
  large?: boolean;
  autoFocus?: boolean;
};

export function SearchBar({ initialQuery = "", large = false, autoFocus = false }: Props) {
  const router = useRouter();
  const [q, setQ] = useState(initialQuery);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const query = q.trim();
    if (!query) return;
    router.push(`/search?q=${encodeURIComponent(query)}`);
  }

  return (
    <form onSubmit={onSubmit} className="w-full">
      <div
        className={`flex overflow-hidden border border-charcoal/15 bg-white shadow-sm transition focus-within:border-signal ${
          large ? "rounded-md" : "rounded"
        }`}
      >
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          autoFocus={autoFocus}
          placeholder="Brand, model, or keywords"
          className={`w-full bg-transparent text-charcoal placeholder:text-charcoal/40 focus:outline-none ${
            large ? "px-4 py-4 text-base md:text-lg" : "px-3 py-2.5 text-sm"
          }`}
          aria-label="Search motorcycle gear"
        />
        <button
          type="submit"
          className={`shrink-0 bg-signal font-semibold text-white transition hover:bg-signal-dark ${
            large ? "px-6 text-base" : "px-4 text-sm"
          }`}
        >
          Search
        </button>
      </div>
    </form>
  );
}
