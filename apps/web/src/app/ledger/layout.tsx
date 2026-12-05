import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ledger",
  description: "A trader's ledger, built from the WhatsApp messages and voice notes they sent.",
};

export default function LedgerLayout({ children }: { children: React.ReactNode }) {
  return children;
}
