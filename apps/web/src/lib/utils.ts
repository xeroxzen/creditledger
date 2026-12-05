import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export type Currency = "USD" | "ZiG";

export const CURRENCIES: Currency[] = ["USD", "ZiG"];

export function formatMoney(amount: number | string, currency: string = "USD"): string {
  const num = typeof amount === "string" ? parseFloat(amount) : amount;
  if (Number.isNaN(num)) return currency === "ZiG" ? "ZiG 0.00" : "$0.00";
  const formatted = Math.abs(num).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const body = currency === "ZiG" ? `ZiG ${formatted}` : `$${formatted}`;
  return num < 0 ? `−${body}` : body;
}

/** Short axis figure with no cents, e.g. "$40" or "ZiG 150". */
export function formatMoneyShort(amount: number, currency: string = "USD"): string {
  const formatted = Math.round(amount).toLocaleString("en-US");
  return currency === "ZiG" ? `ZiG ${formatted}` : `$${formatted}`;
}

export function txTypeLabel(txType: string): string {
  switch (txType) {
    case "sale":
      return "Sale";
    case "purchase":
      return "Stock";
    case "expense":
      return "Expense";
    case "loan_in":
      return "Loan in";
    case "loan_out":
      return "Credit out";
    default:
      return txType;
  }
}

const INFLOW_TYPES = new Set(["sale", "loan_in"]);

/** Sales and loans received are money in. Stock, expenses and credit given are money out. */
export function isMoneyIn(txType: string): boolean {
  return INFLOW_TYPES.has(txType);
}

const LANGUAGE_NAMES: Record<string, string> = {
  en: "English",
  sn: "Shona",
  nd: "Ndebele",
};

export function languageName(code: string): string {
  return LANGUAGE_NAMES[code] ?? code;
}

/**
 * The API sends UTC timestamps. Some database drivers drop the offset, and the
 * browser would then read the value as local time, so add it back.
 */
export function parseApiDate(value: string): Date {
  const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value);
  return new Date(hasZone ? value : `${value}Z`);
}

export function dayKey(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function formatDay(date: Date): string {
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

export function formatTime(date: Date): string {
  return date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
}

export interface DayPoint {
  key: string;
  date: Date;
  moneyIn: number;
  moneyOut: number;
}

interface SeriesTx {
  tx_type: string;
  amount: string | number;
  currency: string;
  occurred_at: string;
}

/**
 * One point per calendar day for the last `days` days ending today, in a single
 * currency. Days with no entries stay in the series at zero, so a quiet day is
 * visible as a gap. Currencies are never added together.
 */
export function dailySeries(
  transactions: SeriesTx[],
  currency: Currency,
  days: number = 14,
  today: Date = new Date(),
): DayPoint[] {
  const points: DayPoint[] = [];
  const byKey = new Map<string, DayPoint>();
  for (let offset = days - 1; offset >= 0; offset -= 1) {
    const date = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset);
    const point = { key: dayKey(date), date, moneyIn: 0, moneyOut: 0 };
    points.push(point);
    byKey.set(point.key, point);
  }

  for (const tx of transactions) {
    if (tx.currency !== currency) continue;
    const point = byKey.get(dayKey(parseApiDate(tx.occurred_at)));
    if (!point) continue;
    const amount = typeof tx.amount === "string" ? parseFloat(tx.amount) : tx.amount;
    if (Number.isNaN(amount)) continue;
    if (isMoneyIn(tx.tx_type)) point.moneyIn += amount;
    else point.moneyOut += amount;
  }

  for (const point of points) {
    point.moneyIn = Math.round(point.moneyIn * 100) / 100;
    point.moneyOut = Math.round(point.moneyOut * 100) / 100;
  }
  return points;
}
