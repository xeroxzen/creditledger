import Link from "next/link";
import {
  ArrowRight,
  FileText,
  KeyRound,
  Mic,
  NotebookPen,
  Trash2,
  UserRoundCheck,
} from "lucide-react";

const STEPS = [
  {
    icon: Mic,
    title: "Send a voice note",
    body: "Talk to Creditledger on WhatsApp the way you talk to a customer, in Shona, Ndebele or English. A text works too.",
    example: "“Ndatengesa madomasi $12”",
  },
  {
    icon: NotebookPen,
    title: "It becomes a ledger",
    body: "Each sale, stock purchase and expense is written down with its amount and currency. USD and ZiG are kept apart.",
    example: "Sale · tomatoes · $12.00",
  },
  {
    icon: FileText,
    title: "Get a statement",
    body: "Every month, a PDF statement of money in, money out and trading days, ready to show a lender or a savings group.",
    example: "November · 22 trading days",
  },
];

const SAFETY = [
  {
    icon: KeyRound,
    title: "No PINs, ever",
    body: "We never ask for a PIN or password. If one is sent by mistake, it is blocked and never stored.",
  },
  {
    icon: UserRoundCheck,
    title: "You own your data",
    body: "A lender only sees a statement you choose to share, through a link that expires.",
  },
  {
    icon: Trash2,
    title: "Delete anytime",
    body: "Undo any entry, or ask for everything to be deleted. Voice notes are never kept.",
  },
];

const primaryLink =
  "inline-flex h-12 items-center gap-2 rounded-control bg-accent px-5 text-[15px] font-medium text-onaccent transition-[background-color,transform] duration-150 hover:bg-accent-strong active:scale-[0.97] motion-reduce:active:scale-100";
const secondaryLink =
  "inline-flex h-12 items-center gap-2 rounded-control bg-wash px-5 text-[15px] font-medium text-ink shadow-[inset_0_0_0_1px_var(--line-strong)] transition-colors duration-150 hover:bg-line";

export default function LandingPage() {
  return (
    <div className="enter">
      <section className="grid gap-10 overflow-x-clip pt-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] lg:items-center lg:pt-10">
        <div>
          <p className="kicker">For market traders, tuckshops and salons</p>
          <h1 className="display mt-5 text-[44px] text-ink sm:text-[64px] lg:text-[80px]">
            <span className="reveal">
              <span>Talk your business</span>
            </span>
            <span className="reveal" style={{ ["--d" as string]: "80ms" }}>
              <span>
                into a <span className="text-accent">credit history</span>
              </span>
            </span>
          </h1>
          <p className="mt-6 max-w-[52ch] text-[17px] leading-7 text-ink-2">
            Creditledger keeps your cashbook from the WhatsApp messages and voice notes you already
            send. No app to install, no forms. At the end of the month you have a statement a lender
            can read.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/demo" className={primaryLink}>
              See live demo
              <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
            </Link>
            <Link href="/statement" className={secondaryLink}>
              View a sample statement
            </Link>
          </div>
        </div>

        <HeroPhone />
      </section>

      <section aria-labelledby="how-title" className="mt-24">
        <h2 id="how-title" className="mono-label">
          How it works
        </h2>
        <ol className="mt-5 grid gap-4 md:grid-cols-3">
          {STEPS.map((step, index) => (
            <li key={step.title} className="panel flex flex-col px-6 py-6">
              <div className="flex items-center justify-between">
                <span className="flex h-10 w-10 items-center justify-center rounded-control bg-ink text-canvas">
                  <step.icon className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                </span>
                <span className="figure text-[13px] text-ink-3">0{index + 1}</span>
              </div>
              <h3 className="display mt-6 text-[24px] text-ink">{step.title}</h3>
              <p className="mt-2 text-ink-2">{step.body}</p>
              <p className="figure mt-auto pt-6 text-[13px] text-ink">{step.example}</p>
            </li>
          ))}
        </ol>
      </section>

      <section
        aria-labelledby="safety-title"
        className="hero relative mt-16 overflow-hidden rounded-[20px] px-6 py-8 sm:px-10 sm:py-10"
      >
        <div aria-hidden="true" className="dots pointer-events-none absolute inset-0" />
        <div className="relative">
          <h2 id="safety-title" className="display text-[32px] sm:text-[40px]">
            Safety first
          </h2>
          <ul className="mt-6 grid gap-6 md:grid-cols-3">
            {SAFETY.map((item) => (
              <li key={item.title} className="flex gap-3">
                <item.icon
                  className="mt-0.5 h-5 w-5 shrink-0"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <div>
                  <h3 className="text-[16px] font-medium">{item.title}</h3>
                  <p className="mt-1 text-ink-2">{item.body}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="mt-20 flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="display max-w-[24ch] text-[28px] text-ink sm:text-[32px]">
          Send a message and watch the ledger write itself.
        </p>
        <Link href="/demo" className={primaryLink}>
          Open the live demo
          <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
        </Link>
      </section>
    </div>
  );
}

/** A still of the chat: one voice note in, one ledger line out. Decorative. */
function HeroPhone() {
  return (
    <div aria-hidden="true" className="relative mx-auto w-full max-w-[340px]">
      <div className="glow absolute -inset-10" />
      <div className="relative overflow-hidden rounded-phone bg-chat-wall shadow-[0_0_0_9px_#16140f,0_0_0_10px_rgba(22,20,15,0.25),0_40px_70px_-30px_rgba(22,20,15,0.45)]">
        <div className="flex items-center gap-3 bg-chat-bar px-4 pb-2.5 pt-4">
          <span className="display flex h-9 w-9 items-center justify-center rounded-full bg-accent text-[17px] text-onaccent">
            C
          </span>
          <div>
            <p className="text-[15px] font-medium leading-5">Creditledger</p>
            <p className="text-[12px] leading-4 text-ink-2">online</p>
          </div>
        </div>
        <div className="flex flex-col gap-2 px-3 py-4">
          <div className="ml-auto max-w-[84%] rounded-[14px] rounded-tr-[4px] bg-chat-mine px-3 py-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-chat-send text-white">
                <Mic className="h-4 w-4" strokeWidth={2} />
              </span>
              <span className="flex h-6 items-center gap-[2px]">
                {[5, 11, 16, 9, 14, 19, 10, 6, 13, 17, 8, 12, 6, 9, 4].map((h, i) => (
                  <span key={i} className="w-[2px] rounded-full bg-ink-3" style={{ height: h }} />
                ))}
              </span>
              <span className="figure text-[12px] text-ink-2">0:04</span>
            </div>
          </div>
          <div className="max-w-[84%] rounded-[14px] rounded-tl-[4px] bg-chat-theirs px-3 py-2 text-[14px] leading-5">
            Recorded: <b className="font-medium">sale, tomatoes $12.00</b>. Money in today: $20.50
          </div>
        </div>
        <div className="paper mx-3 mb-4 rounded-[10px] px-3 py-2.5">
          <p className="mono-label">Ledger, today</p>
          <ul className="figure mt-1.5 grid gap-1 text-[12.5px]">
            <li className="row-fresh -mx-1 flex justify-between rounded-[4px] px-1">
              <span>Sale tomatoes</span>
              <span>$12.00</span>
            </li>
            <li className="flex justify-between text-ink-2">
              <span>Sale onions</span>
              <span>$8.50</span>
            </li>
            <li className="flex justify-between text-ink-2">
              <span>Transport</span>
              <span>&minus;ZiG 150.00</span>
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
