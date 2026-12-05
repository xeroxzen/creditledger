"use client";

import { useEffect, useRef, useState } from "react";
import type { DashboardSummary } from "@/lib/api";
import { cn, formatMoney, type Currency } from "@/lib/utils";

/** Counts from the old value to the new one so a change on a live screen is seen. */
function useTween(value: number, durationMs = 450): number {
  const [shown, setShown] = useState(value);
  const shownRef = useRef(value);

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
      const eased = 1 - Math.pow(1 - t, 3);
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
      <p className="label">{name}, net</p>
      <p
        className={cn(
          "mt-1",
          compact ? "text-[24px] leading-8" : "text-[28px] leading-9 sm:text-[34px] sm:leading-10",
          net < 0 ? "text-out" : "text-ink",
        )}
      >
        <Money value={net} currency={currency} lead />
      </p>
      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-[13px] leading-5">
        <dt className="text-ink-2">Money in</dt>
        <dd className="text-right text-ink sm:text-left">
          <Money value={moneyIn} currency={currency} />
        </dd>
        <dt className="text-ink-2">Money out</dt>
        <dd className="text-right text-out sm:text-left">
          <Money value={moneyOut} currency={currency} />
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
