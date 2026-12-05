import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "https://creditledger-zw.pages.dev";
const OUT_DIR = resolve(import.meta.dirname, "../submission/screenshots");
const VIEWPORT = { width: 1500, height: 1000 };
const ROUTES = [
  { path: "/", name: "home" },
  { path: "/demo", name: "demo" },
  { path: "/statement", name: "statement" },
] as const;

async function main(): Promise<void> {
  await mkdir(OUT_DIR, { recursive: true });
  const browser = await chromium.launch();
  const failures: string[] = [];
  try {
    const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 2 });
    for (const route of ROUTES) {
      const url = new URL(route.path, BASE_URL).toString();
      const response = await page.goto(url, { waitUntil: "networkidle" });
      const status = response?.status() ?? 0;
      const title = await page.title();
      // Static hosts answer unknown paths with 200, so the title is the real check.
      if (status !== 200 || !title.includes("Creditledger")) {
        failures.push(`${url}: status ${status}, title "${title}"`);
        continue;
      }
      const file = resolve(OUT_DIR, `${route.name}.png`);
      await page.screenshot({ path: file });
      console.log(`saved ${file}`);
    }
  } finally {
    await browser.close();
  }
  if (failures.length > 0) {
    throw new Error(`Not a Creditledger page:\n${failures.join("\n")}`);
  }
}

main().catch((err: unknown) => {
  console.error(err);
  process.exit(1);
});
