"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/demo", label: "Demo" },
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
    <header className="material sticky top-0 z-30">
      <div className="mx-auto flex h-[52px] w-full max-w-[1120px] items-center justify-between gap-4 px-5 sm:px-6">
        <Link href="/" className="display shrink-0 rounded-[8px] text-[19px] text-ink">
          Creditledger
        </Link>

        <nav aria-label="Main" className="-mr-2 overflow-x-auto">
          <ul className="flex items-center">
            {LINKS.map((link) => {
              const active = isActive(pathname, link.href);
              return (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex h-11 items-center whitespace-nowrap rounded-full px-3.5 text-[14px] transition-colors duration-200",
                      active ? "text-ink" : "text-ink-2 hover:text-ink",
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
