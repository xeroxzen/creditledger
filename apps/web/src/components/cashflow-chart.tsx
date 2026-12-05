"use client";

import { useState } from "react";
import { cn, formatDay, formatMoney, formatMoneyShort, type Currency, type DayPoint } from "@/lib/utils";

const PLOT_HEIGHT = 132;

function sum(points: DayPoint[], key: "moneyIn" | "moneyOut"): number {
  return Math.round(points.reduce((total, p) => total + p[key], 0) * 100) / 100;
}

/**
 * Fourteen calendar days in one currency. Money in rises above the line and
 * money out hangs below it, both on the same scale, so a day's bars can be
 * compared by eye. Days with no entries are left as gaps.
 */
export function CashflowChart({
  points,
  currency,
  title,
}: {
  points: DayPoint[];
  currency: Currency;
  title: string;
}) {
  const [activeKey, setActiveKey] = useState<string | null>(null);

  const maxIn = Math.max(0, ...points.map((p) => p.moneyIn));
  const maxOut = Math.max(0, ...points.map((p) => p.moneyOut));
  const span = maxIn + maxOut;
  const isEmpty = span === 0;

  const upHeight = isEmpty ? PLOT_HEIGHT : Math.round((maxIn / span) * PLOT_HEIGHT);
  const downHeight = PLOT_HEIGHT - upHeight;
  const scale = isEmpty ? 0 : PLOT_HEIGHT / span;

  const active = points.find((p) => p.key === activeKey) ?? null;
  const readout = active
    ? { label: formatDay(active.date), moneyIn: active.moneyIn, moneyOut: active.moneyOut }
    : { label: "14 days", moneyIn: sum(points, "moneyIn"), moneyOut: sum(points, "moneyOut") };

  return (
    <figure className="min-w-0">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="sr-only">{title}</span>
        <span
          className={cn(
            "figure ml-auto text-[12px] leading-5 text-ink-2 transition-opacity duration-150",
            active ? "opacity-100" : "opacity-0",
          )}
          aria-live="off"
        >
          {readout.label}
          <span className="ml-2.5 text-ink">{formatMoney(readout.moneyIn, currency)} in</span>
          <span className="ml-2.5">{formatMoney(readout.moneyOut, currency)} out</span>
        </span>
      </figcaption>

      {isEmpty ? (
        <p className="mt-3 border-y border-line py-6 text-[13px] text-ink-2">
          No {currency === "USD" ? "US dollar" : "ZiG"} entries in the last 14 days
        </p>
      ) : (
        <div className="mt-3" aria-hidden="true" onPointerLeave={() => setActiveKey(null)}>
          <div className="relative">
            {maxIn > 0 && (
              <span className="figure absolute left-0 top-0 -translate-y-1/2 bg-surface pr-1.5 text-[11px] leading-none text-ink-3">
                {formatMoneyShort(maxIn, currency)}
              </span>
            )}
            {maxOut > 0 && (
              <span className="figure absolute bottom-0 left-0 translate-y-1/2 bg-surface pr-1.5 text-[11px] leading-none text-ink-3">
                {formatMoneyShort(maxOut, currency)}
              </span>
            )}
            <div className="border-y border-line">
              <div className="grid grid-cols-[repeat(14,minmax(0,1fr))] pl-12 sm:pl-14">
                {points.map((p, index) => {
                  const isLast = index === points.length - 1;
                  const isActive = p.key === activeKey;
                  const dimmed = activeKey !== null && !isActive;
                  return (
                    <button
                      key={p.key}
                      type="button"
                      tabIndex={-1}
                      onPointerEnter={() => setActiveKey(p.key)}
                      onClick={() => setActiveKey(p.key)}
                      className={cn(
                        "flex cursor-default flex-col items-center transition-opacity duration-150",
                        dimmed && "opacity-40",
                      )}
                    >
                      <span
                        className="flex w-full items-end justify-center border-b border-line-strong"
                        style={{ height: upHeight }}
                      >
                        <span
                          className={cn(
                            "bar-grow w-[54%] max-w-[18px] rounded-t-[4px]",
                            isLast ? "bg-accent" : "bg-ink",
                          )}
                          style={{
                            height: Math.round(p.moneyIn * scale),
                            ["--d" as string]: `${index * 28}ms`,
                          }}
                        />
                      </span>
                      <span className="flex w-full justify-center" style={{ height: downHeight }}>
                        <span
                          className="bar-grow-down w-[54%] max-w-[18px] rounded-b-[4px] bg-out-soft"
                          style={{
                            height: Math.round(p.moneyOut * scale),
                            ["--d" as string]: `${index * 28 + 120}ms`,
                          }}
                        />
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
          <div className="grid grid-cols-[repeat(14,minmax(0,1fr))] pl-12 pt-1.5 sm:pl-14">
            {points.map((p, index) => {
              const showMonth = index === 0 || p.date.getDate() === 1;
              return (
                <span
                  key={p.key}
                  className={cn(
                    "figure text-center text-[11px] leading-4",
                    p.key === activeKey ? "text-ink" : "text-ink-3",
                  )}
                >
                  {p.date.getDate()}
                  {showMonth && (
                    <span className="block font-sans text-[11px] leading-4">
                      {p.date.toLocaleDateString("en-GB", { month: "short" })}
                    </span>
                  )}
                </span>
              );
            })}
          </div>
        </div>
      )}

      <table className="sr-only">
        <caption>{title}, by day</caption>
        <thead>
          <tr>
            <th scope="col">Day</th>
            <th scope="col">Money in</th>
            <th scope="col">Money out</th>
          </tr>
        </thead>
        <tbody>
          {points.map((p) => (
            <tr key={p.key}>
              <th scope="row">{formatDay(p.date)}</th>
              <td>{formatMoney(p.moneyIn, currency)}</td>
              <td>{formatMoney(p.moneyOut, currency)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
