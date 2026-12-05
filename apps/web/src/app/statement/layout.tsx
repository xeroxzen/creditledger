import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Monthly statement",
  description:
    "The monthly trading statement a trader can share with a lender: money in, money out and trading days, by currency.",
};

export default function StatementLayout({ children }: { children: React.ReactNode }) {
  return children;
}
