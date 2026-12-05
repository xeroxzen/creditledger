import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Statement",
  description: "A preview of the monthly trading statement a trader can share with a lender.",
};

export default function StatementLayout({ children }: { children: React.ReactNode }) {
  return children;
}
