"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/demo", label: "Live demo" },
];

export function Navbar() {
  const pathname = usePathname();

  return (
    <header className="border-b border-line bg-canvas">
      <div className="mx-auto flex h-14 w-full max-w-[1320px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5 rounded-control">
          <LedgerMark />
          <span className="font-serif text-[19px] leading-none tracking-[-0.01em] text-ink">
            Creditledger
          </span>
        </Link>

        <nav aria-label="Main" className="flex items-center gap-0.5 rounded-[10px] bg-wash p-[3px]">
          {LINKS.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex h-10 items-center rounded-[7px] px-3 text-sm transition-colors duration-150 sm:h-8",
                  active
                    ? "bg-surface font-medium text-ink shadow-[0_0_0_1px_var(--line),0_1px_1px_rgba(28,38,33,0.05)]"
                    : "text-ink-2 hover:text-ink",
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

/* A ruled page with one entry line in each ink. Drawn here, not a brand asset. */
function LedgerMark() {
  return (
    <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
      <rect x="1" y="1" width="20" height="20" rx="5" fill="var(--ink)" />
      <path d="M8 5v12" stroke="rgba(255,255,255,0.35)" strokeWidth="1" />
      <path d="M10.5 8h6" stroke="#fff" strokeWidth="1.5" strokeLinecap="round" />
      <path d="M10.5 11h4" stroke="#fff" strokeWidth="1.5" strokeLinecap="round" />
      <path d="M10.5 14h5" stroke="#e58a76" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}
