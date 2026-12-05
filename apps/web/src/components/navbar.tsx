"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/demo", label: "Live demo" },
  { href: "/ledger", label: "Ledger" },
  { href: "/statement", label: "Statement" },
];

/* A static export serves /demo as /demo/, so compare without the trailing slash. */
function isActive(pathname: string, href: string): boolean {
  const path = pathname.length > 1 ? pathname.replace(/\/$/, "") : pathname;
  return path === href;
}

export function Navbar() {
  const pathname = usePathname() ?? "/";

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-canvas/90 backdrop-blur">
      <div className="mx-auto flex h-16 w-full max-w-[1360px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex shrink-0 items-center gap-2.5 rounded-control">
          <span
            aria-hidden="true"
            className="display flex h-8 w-8 items-center justify-center rounded-[8px] bg-accent text-[16px] text-onaccent"
          >
            C
          </span>
          <span className="display text-[17px] text-ink">Creditledger</span>
        </Link>

        <nav aria-label="Main" className="-mr-2 overflow-x-auto">
          <ul className="flex items-center gap-1">
            {LINKS.map((link) => {
              const active = isActive(pathname, link.href);
              return (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex h-11 items-center whitespace-nowrap rounded-control px-3 text-[14px] transition-colors duration-150 sm:h-9",
                      active
                        ? "bg-wash font-medium text-ink"
                        : "text-ink-2 hover:bg-wash hover:text-ink",
                    )}
                  >
                    {link.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
