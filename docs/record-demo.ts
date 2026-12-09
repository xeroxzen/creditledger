import { execFileSync } from "node:child_process";
import { mkdir, readdir, rm } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium, type Locator, type Page } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "https://creditledger-zw.pages.dev";
const OUT_DIR = resolve(import.meta.dirname, "../submission");
const TMP_VIDEO_DIR = resolve(OUT_DIR, ".tmp-video");
const OUT_MP4 = resolve(OUT_DIR, "demo.mp4");
const VIEWPORT = { width: 1600, height: 900 };

const OVERLAY_SCRIPT = `
(() => {
  if (window.__demoOverlayInstalled) return;
  window.__demoOverlayInstalled = true;

  const ensureNodes = () => {
    if (!document.body) return;
    if (!document.getElementById("__demo_style")) {
      const style = document.createElement("style");
      style.id = "__demo_style";
      style.textContent = \`
        #__demo_cursor {
          position: fixed;
          left: -40px;
          top: -40px;
          width: 22px;
          height: 22px;
          border-radius: 9999px;
          background: rgba(22, 20, 15, 0.22);
          border: 2.5px solid #16140f;
          box-shadow: 0 2px 10px rgba(0,0,0,0.22), 0 0 0 2px rgba(255,255,255,0.85);
          transform: translate(-50%, -50%);
          pointer-events: none;
          z-index: 2147483647;
          transition: transform 120ms ease, background-color 120ms ease;
        }
        #__demo_cursor.clicking {
          transform: translate(-50%, -50%) scale(0.76);
          background: rgba(22, 20, 15, 0.42);
        }
        .__demo_ripple {
          position: fixed;
          width: 20px;
          height: 20px;
          border-radius: 9999px;
          border: 2.5px solid rgba(22, 20, 15, 0.55);
          transform: translate(-50%, -50%) scale(0.8);
          opacity: 0.9;
          pointer-events: none;
          z-index: 2147483646;
          animation: __demo_ripple_anim 460ms ease-out forwards;
        }
        @keyframes __demo_ripple_anim {
          to {
            transform: translate(-50%, -50%) scale(2.8);
            opacity: 0;
          }
        }
        #__demo_caption {
          position: fixed;
          left: 50%;
          bottom: 12px;
          transform: translateX(-50%) translateY(8px);
          max-width: 960px;
          padding: 9px 20px;
          border-radius: 9999px;
          background: rgba(22, 20, 15, 0.92);
          color: #faf8f4;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, sans-serif;
          font-size: 15px;
          font-weight: 500;
          letter-spacing: -0.01em;
          line-height: 1.3;
          text-align: center;
          box-shadow: 0 10px 28px rgba(0, 0, 0, 0.25), inset 0 0 0 1px rgba(255, 255, 255, 0.12);
          backdrop-filter: blur(10px);
          pointer-events: none;
          z-index: 2147483645;
          opacity: 0;
          transition: opacity 220ms ease, transform 220ms ease;
        }
        #__demo_caption.visible {
          opacity: 1;
          transform: translateX(-50%) translateY(0);
        }
      \`;
      document.head.appendChild(style);
    }
    if (!document.getElementById("__demo_cursor")) {
      const cursor = document.createElement("div");
      cursor.id = "__demo_cursor";
      document.body.appendChild(cursor);
    }
    if (!document.getElementById("__demo_caption")) {
      const caption = document.createElement("div");
      caption.id = "__demo_caption";
      document.body.appendChild(caption);
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", ensureNodes);
  } else {
    ensureNodes();
  }

  window.__setDemoCursor = (x, y) => {
    ensureNodes();
    const el = document.getElementById("__demo_cursor");
    if (el) {
      el.style.left = x + "px";
      el.style.top = y + "px";
    }
  };

  window.__demoClickFx = (x, y) => {
    ensureNodes();
    const el = document.getElementById("__demo_cursor");
    if (el) {
      el.classList.add("clicking");
      setTimeout(() => el.classList.remove("clicking"), 150);
    }
    const ripple = document.createElement("div");
    ripple.className = "__demo_ripple";
    ripple.style.left = x + "px";
    ripple.style.top = y + "px";
    document.body.appendChild(ripple);
    setTimeout(() => ripple.remove(), 500);
  };

  window.__setDemoCaption = (text) => {
    ensureNodes();
    const el = document.getElementById("__demo_caption");
    if (!el) return;
    if (!text) {
      el.classList.remove("visible");
      return;
    }
    el.textContent = text;
    el.classList.add("visible");
  };
})();
`;

let cursorX = 800;
let cursorY = 450;

async function setCaption(page: Page, text: string): Promise<void> {
  await page.evaluate((t) => {
    (window as unknown as { __setDemoCaption?: (s: string) => void }).__setDemoCaption?.(t);
  }, text);
}

async function moveCursor(page: Page, targetX: number, targetY: number, steps = 22): Promise<void> {
  const startX = cursorX;
  const startY = cursorY;
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    const ease = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    const x = startX + (targetX - startX) * ease;
    const y = startY + (targetY - startY) * ease;
    await page.mouse.move(x, y);
    await page.evaluate(
      ([cx, cy]) => {
        (window as unknown as { __setDemoCursor?: (a: number, b: number) => void }).__setDemoCursor?.(cx, cy);
      },
      [x, y] as const,
    );
    await page.waitForTimeout(16);
  }
  cursorX = targetX;
  cursorY = targetY;
}

async function clickSmooth(page: Page, locator: Locator): Promise<void> {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error("Target element has no bounding box");
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await moveCursor(page, x, y);
  await page.waitForTimeout(140);
  await page.evaluate(
    ([cx, cy]) => {
      (window as unknown as { __demoClickFx?: (a: number, b: number) => void }).__demoClickFx?.(cx, cy);
    },
    [x, y] as const,
  );
  await locator.click();
}

async function smoothScroll(page: Page, targetY: number, durationMs = 1200): Promise<void> {
  await page.evaluate(
    ({ y, duration }) =>
      new Promise<void>((res) => {
        const startY = window.scrollY;
        const delta = y - startY;
        const start = performance.now();
        const step = (now: number) => {
          const p = Math.min(1, (now - start) / duration);
          const ease = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
          window.scrollTo(0, startY + delta * ease);
          if (p < 1) requestAnimationFrame(step);
          else res();
        };
        requestAnimationFrame(step);
      }),
    { y: targetY, duration: durationMs },
  );
}

async function runDemoStep(page: Page, label: string, captionDuring: string, captionAfter: string, pauseAfterMs = 2800): Promise<void> {
  const btn = page.getByRole("button", { name: label });
  await btn.waitFor({ state: "visible", timeout: 15000 });
  await setCaption(page, captionDuring);
  await clickSmooth(page, btn);

  // Wait for sending state (buttons disable) or immediate reply, then wait until enabled again.
  await page.waitForTimeout(350);
  await page.waitForFunction(
    (btnLabel) => {
      const buttons = Array.from(document.querySelectorAll("nav[aria-label='Demo script'] button"));
      const target = buttons.find((b) => b.textContent?.includes(btnLabel));
      return target ? !(target as HTMLButtonElement).disabled : true;
    },
    label,
    { timeout: 35000 },
  );

  await setCaption(page, captionAfter);
  await page.waitForTimeout(pauseAfterMs);
}

async function main(): Promise<void> {
  await rm(TMP_VIDEO_DIR, { recursive: true, force: true });
  await mkdir(TMP_VIDEO_DIR, { recursive: true });

  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({
      viewport: VIEWPORT,
      deviceScaleFactor: 1,
      recordVideo: {
        dir: TMP_VIDEO_DIR,
        size: VIEWPORT,
      },
    });
    await context.addInitScript(OVERLAY_SCRIPT);
    const page = await context.newPage();

    // Scene 1: Trader Dashboard
    console.log("Scene 1: Dashboard");
    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForTimeout(700);
    // Select Mai Chipo if she is in the trader selector so we show full 30-day multi-currency data
    const traderSelect = page.locator("select").first();
    if (await traderSelect.isVisible().catch(() => false)) {
      const maiChipoValue = await traderSelect
        .locator("option")
        .evaluateAll((opts) => {
          const match = opts.find((o) => o.textContent?.includes("Mai Chipo")) as HTMLOptionElement | undefined;
          return match?.value ?? null;
        });
      if (maiChipoValue) {
        await traderSelect.selectOption(maiChipoValue);
        await page.waitForTimeout(900);
      }
    }
    await setCaption(page, "Creditledger turns everyday WhatsApp messages into a multi-currency ledger and credit history.");
    await page.waitForTimeout(2800);

    await smoothScroll(page, 380, 1100);
    await setCaption(page, "Each trader gets USD and ZiG totals, trading-day consistency, and weekly AI insights.");
    await page.waitForTimeout(2200);

    await smoothScroll(page, 0, 900);
    await page.waitForTimeout(400);

    // Navigate to /demo
    const demoLink = page.getByRole("link", { name: /live demo/i }).first();
    await clickSmooth(page, demoLink);
    await page.waitForURL("**/demo**", { timeout: 15000 });

    // Wait for live ledger to finish loading
    console.log("Scene 2: Live demo loaded");
    await page.getByText("US dollars").waitFor({ state: "visible", timeout: 20000 });
    await page.waitForTimeout(900);
    await setCaption(page, "Live demo: WhatsApp chat simulator on the left, real-time USD and ZiG ledger on the right.");
    await page.waitForTimeout(2600);

    // Scene 3: Shona sale
    console.log("Scene 3: Shona sale");
    await runDemoStep(
      page,
      "A sale, in Shona",
      'Sending a Shona sale: "ndatengesa madomasi $12"',
      "Logged as a USD 12.00 tomato sale via CAIMEX (gemini-3.6-flash), with a Shona reply and undo option.",
      2800,
    );

    // Scene 4: Two entries, two currencies
    console.log("Scene 4: Multi-currency message");
    await runDemoStep(
      page,
      "Two entries in one message",
      'Sending two currencies in one message: "bought stock $30 from Mbare and paid transport ZiG 150"',
      "Split into two separate entries: USD 30.00 stock purchase and ZiG 150 transport expense. Currencies never mix.",
      3000,
    );

    // Scene 5: Ndebele sale
    console.log("Scene 5: Ndebele sale");
    await runDemoStep(
      page,
      "A sale, in Ndebele",
      'Sending a Ndebele sale: "ngithengise itamatisi $15"',
      "Logged as a USD 15.00 tomato sale with a Ndebele confirmation and undo command.",
      2800,
    );

    // Scene 6: Low-confidence clarification
    console.log("Scene 6: Ambiguous message");
    await runDemoStep(
      page,
      "An unclear message",
      'Testing an ambiguous message: "maybe 5"',
      "Confidence is below 0.7, so Creditledger asks a clarifying question instead of guessing.",
      2600,
    );

    // Scene 7: Safety guard blocks PIN
    console.log("Scene 7: Safety guard");
    await runDemoStep(
      page,
      "A PIN sent by mistake",
      'Testing safety guard: "My EcoCash PIN is 4829"',
      "Blocked locally before storage or any AI call. The ledger stays untouched and the trader gets a warning.",
      2800,
    );

    // Scene 8: Statement generation in chat
    console.log("Scene 8: Statement command");
    await runDemoStep(
      page,
      "Ask for the statement",
      'Sending "statement" to generate a lender-ready monthly PDF...',
      "Monthly statement generated with an expiring share link and a scam-prevention footer.",
      2800,
    );

    // Scene 9: Open /statement page
    console.log("Scene 9: Statement view");
    const statementNav = page.getByRole("link", { name: /Statement/i }).first();
    if (await statementNav.isVisible().catch(() => false)) {
      await clickSmooth(page, statementNav);
      await page.waitForURL("**/statement**", { timeout: 15000 });
    } else {
      await page.goto(new URL("/statement", BASE_URL).toString(), { waitUntil: "networkidle" });
    }

    await page.getByRole("heading", { name: /Monthly statement/i }).waitFor({ state: "visible", timeout: 15000 });
    await page.waitForTimeout(1200);
    await setCaption(page, "What a lender sees: 30-day income, expenses, net cash flow per currency, and active trading days.");
    await page.waitForTimeout(2400);

    await smoothScroll(page, 620, 1600);
    await setCaption(page, 'Labelled "Self-reported by trader, AI-structured." Owned and shared only by the trader.');
    await page.waitForTimeout(2800);

    await setCaption(page, "Creditledger · creditledger-zw.pages.dev");
    await page.waitForTimeout(2200);

    await context.close();
  } finally {
    await browser.close();
  }

  // Convert Playwright's .webm to H.264 .mp4 for universal playback
  const files = await readdir(TMP_VIDEO_DIR);
  const webm = files.find((f) => f.endsWith(".webm"));
  if (!webm) throw new Error(`No .webm recording found in ${TMP_VIDEO_DIR}`);

  const webmPath = resolve(TMP_VIDEO_DIR, webm);
  console.log(`Transcoding ${webmPath} -> ${OUT_MP4}`);
  execFileSync(
    "ffmpeg",
    [
      "-y",
      "-i",
      webmPath,
      "-c:v",
      "libx264",
      "-preset",
      "slow",
      "-crf",
      "18",
      "-pix_fmt",
      "yuv420p",
      "-movflags",
      "+faststart",
      OUT_MP4,
    ],
    { stdio: "inherit" },
  );

  await rm(TMP_VIDEO_DIR, { recursive: true, force: true });
  console.log(`Done! Saved demo video to ${OUT_MP4}`);
}

main().catch((err: unknown) => {
  console.error(err);
  process.exit(1);
});
