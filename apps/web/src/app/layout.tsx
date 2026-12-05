import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Navbar } from "@/components/navbar";

/*
  Apple's system faces, with no web font download. On other platforms the stack falls back
  to the platform's own interface face.
*/
const FONT_VARS = {
  "--font-sans":
    '-apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", system-ui, "Segoe UI", Roboto, sans-serif',
  "--font-display":
    '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", system-ui, "Segoe UI", Roboto, sans-serif',
  "--font-rounded":
    'ui-rounded, "SF Pro Rounded", -apple-system, BlinkMacSystemFont, system-ui, "Segoe UI", Roboto, sans-serif',
  "--font-mono": 'ui-monospace, "SF Mono", Menlo, monospace',
} as React.CSSProperties;

export const metadata: Metadata = {
  title: {
    default: "Creditledger, a cashbook kept from WhatsApp messages",
    template: "%s | Creditledger",
  },
  description:
    "Creditledger turns the WhatsApp messages and voice notes that informal traders already send into a ledger and a monthly statement a lender can read.",
};

export const viewport: Viewport = {
  themeColor: "#f5f5f7",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" style={FONT_VARS}>
      <body className="font-sans">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-50 focus:rounded-control focus:bg-accent focus:px-3 focus:py-2 focus:text-onaccent"
        >
          Skip to content
        </a>
        <Navbar />
        <main id="main" className="mx-auto w-full max-w-[1120px] px-5 pb-28 pt-10 sm:px-6">
          {children}
        </main>
      </body>
    </html>
  );
}
