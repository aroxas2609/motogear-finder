"use client";

import { useEffect, useState } from "react";

type Props = {
  src: string;
  alt?: string;
  className?: string;
};

/** Native lazy-load with a short fade-in once the image decodes. */
export function LazyImage({ src, alt = "", className = "" }: Props) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setLoaded(false);
    setFailed(false);
  }, [src]);

  if (failed || !src) {
    return <div className={`bg-steel/20 ${className}`} aria-hidden />;
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={alt}
      loading="lazy"
      decoding="async"
      onLoad={() => setLoaded(true)}
      onError={() => setFailed(true)}
      className={`${className} transition-opacity duration-300 ${
        loaded ? "opacity-100" : "opacity-60"
      }`}
    />
  );
}
