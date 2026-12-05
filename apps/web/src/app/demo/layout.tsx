import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Live demo",
  description:
    "Send a message as a trader and see Creditledger write it into the ledger. Runs without the internet.",
};

export default function DemoLayout({ children }: { children: React.ReactNode }) {
  return children;
}
