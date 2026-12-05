import type { Metadata, Viewport } from "next";
import { DM_Mono, Figtree } from "next/font/google";
import "./globals.css";
import { Navbar } from "@/components/navbar";

/* Figtree: round, open letterforms at a light weight. One family for text and display. */
const sans = Figtree({ subsets: ["latin"], variable: "--font-sans", display: "swap" });
const mono = DM_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
  weight: ["400", "500"],
});


export const metadata: Metadata = {
  title: {
    default: "Creditledger, a cashbook kept from WhatsApp messages",
    template: "%s | Creditledger",
  },
  description:
    "Creditledger turns the WhatsApp messages and voice notes that informal traders already send into a ledger and a monthly statement a lender can read.",
};

export const viewport: Viewport = {
  themeColor: "#ffffff",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable}`}>
      <body className="font-sans">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-50 focus:rounded-control focus:bg-accent focus:px-3 focus:py-2 focus:text-onaccent"
        >
          Skip to content
        </a>
        <Navbar />
        <main id="main" className="mx-auto w-full max-w-[1360px] px-4 pb-24 pt-8 sm:px-6 lg:px-8">
          {children}
        </main>
      </body>
    </html>
  );
}
