import Link from "next/link";

const DEFAULT_TEXT =
  "MotoGear Finder may earn a commission when you buy through links on this site, at no extra cost to you.";

type Props = {
  text?: string | null;
  compact?: boolean;
};

export function AffiliateDisclosure({ text, compact = false }: Props) {
  const body = (text || DEFAULT_TEXT).trim();
  if (compact) {
    return (
      <p className="text-xs text-charcoal/45">
        {body}{" "}
        <Link href="/about#affiliates" className="underline-offset-2 hover:text-signal hover:underline">
          Learn more
        </Link>
      </p>
    );
  }
  return (
    <p className="text-sm text-charcoal/60">
      <span className="font-medium text-charcoal/70">Affiliate disclosure. </span>
      {body}
    </p>
  );
}
