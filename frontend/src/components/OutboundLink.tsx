import { AnchorHTMLAttributes, ReactNode } from "react";

type Props = AnchorHTMLAttributes<HTMLAnchorElement> & {
  href: string;
  children: ReactNode;
  /** When true, mark as sponsored for affiliate disclosure compliance. */
  affiliate?: boolean;
};

/** External deal / shop link with correct rel attributes for affiliates. */
export function OutboundLink({
  href,
  children,
  affiliate = false,
  className,
  ...rest
}: Props) {
  const rel = affiliate
    ? "sponsored noopener noreferrer"
    : "noopener noreferrer";

  return (
    <a href={href} target="_blank" rel={rel} className={className} {...rest}>
      {children}
    </a>
  );
}
