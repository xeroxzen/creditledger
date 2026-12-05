"use client";

import { useEffect, useRef, useState } from "react";
import type { DashboardSummary } from "@/lib/api";
import { cn, formatMoney, type Currency } from "@/lib/utils";

/** Counts from the old value to the new one so a change on a live screen is seen. */
function useTween(value: number, durationMs = 900): number {
  const [shown, setShown] = useState(0);
  const shownRef = useRef(0);

  useEffect(() => {
    const from = shownRef.current;
    if (from === value) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      shownRef.current = value;
      setShown(value);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 4);
      const next = t === 1 ? value : from + (value - from) * eased;
      shownRef.current = next;
      setShown(next);
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, durationMs]);

  return shown;
}

export function Money({
  value,
  currency,
  lead = false,
  className,
}: {
  value: number;
  currency: Currency;
  /** Lead figures use the text face. Columns of figures use the mono face. */
  lead?: boolean;
  className?: string;
}) {
  const shown = useTween(value);
  return (
    <span className={cn(lead ? "figure-lead" : "figure", "whitespace-nowrap", className)}>
      <span aria-hidden="true">{formatMoney(shown, currency)}</span>
      <span className="sr-only">{formatMoney(value, currency)}</span>
    </span>
  );
}

function CurrencyBlock({
  name,
  currency,
  moneyIn,
  moneyOut,
  net,
  compact,
}: {
  name: string;
  currency: Currency;
  moneyIn: number;
  moneyOut: number;
  net: number;
  compact: boolean;
}) {
  return (
    <div className="min-w-0">
      <p className="mono-label">{name}, net</p>
      <p
        className={cn(
          "mt-2 text-ink",
          compact
            ? "text-[30px] leading-[1] sm:text-[34px]"
            : "text-[40px] leading-[0.95] sm:text-[56px] xl:text-[68px]",
        )}
      >
        <Money value={net} currency={currency} lead />
      </p>
      <dl
        className={cn(
          "grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px] leading-5",
          compact ? "mt-3" : "mt-5",
        )}
      >
        <dt className="text-ink-3">Money in</dt>
        <dd className="text-ink">
          <Money value={moneyIn} currency={currency} />
        </dd>
        <dt className="text-ink-3">Money out</dt>
        <dd className="text-neg">
          <Money value={-moneyOut} currency={currency} />
        </dd>
      </dl>
    </div>
  );
}

/**
 * Thirty-day totals. US dollars and ZiG each get their own block and are never
 * added together.
 */
export function MoneySummary({
  summary,
  compact = false,
}: {
  summary: DashboardSummary;
  compact?: boolean;
}) {
  return (
    <div className={cn("grid grid-cols-2", compact ? "gap-x-6" : "gap-x-6 sm:gap-x-12")}>
      <CurrencyBlock
        name="US dollars"
        currency="USD"
        moneyIn={summary.total_income_usd}
        moneyOut={summary.total_expenses_usd}
        net={summary.net_usd}
        compact={compact}
      />
      <CurrencyBlock
        name="ZiG"
        currency="ZiG"
        moneyIn={summary.total_income_zig}
        moneyOut={summary.total_expenses_zig}
        net={summary.net_zig}
        compact={compact}
      />
    </div>
  );
}
