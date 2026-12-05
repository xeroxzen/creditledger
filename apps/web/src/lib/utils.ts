import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatMoney(amount: number | string, currency: string = "USD"): string {
  const num = typeof amount === "string" ? parseFloat(amount) : amount;
  if (Number.isNaN(num)) return currency === "ZiG" ? "ZiG 0.00" : "$0.00";
  const formatted = num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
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
      return "Loan In";
    case "loan_out":
      return "Credit Out";
    default:
      return txType;
  }
}
