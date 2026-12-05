"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/demo", label: "Live demo" },
  { href: "/ledger", label: "Ledger" },
  { href: "/statement", label: "Statement" },
];

/* The static export serves /demo as /demo/, so compare without the trailing slash. */
function isActive(pathname: string | null, href: string): boolean {
  const path = pathname && pathname.length > 1 ? pathname.replace(/\/$/, "") : pathname;
  return path === href;
}

export function Navbar() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 bg-canvas/80 backdrop-blur-md">
      <div className="mx-auto flex h-16 w-full max-w-[1360px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5 rounded-control">
          <ReceiptMark />
          <span className="display text-[20px] text-ink">Creditledger</span>
        </Link>

        <nav aria-label="Main" className="flex items-center gap-1">
          {LINKS.map((link) => {
            const active = isActive(pathname, link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex h-11 items-center rounded-control px-3.5 text-sm transition-colors duration-150 sm:h-9",
                  active ? "bg-wash text-ink" : "text-ink-2 hover:text-ink",
                )}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}

/* A till receipt with a torn lower edge, on a marigold tile. Drawn here, not a brand asset. */
function ReceiptMark() {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
      <rect width="26" height="26" rx="6" fill="var(--accent)" />
      <path
        d="M8 6h10v13.5l-1.67-1.4-1.66 1.4-1.67-1.4-1.67 1.4-1.66-1.4L8 19.5V6Z"
        fill="var(--on-accent)"
      />
      <path
        d="M10.5 9.5h5M10.5 12.5h5M10.5 15.5h3"
        stroke="var(--accent)"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
