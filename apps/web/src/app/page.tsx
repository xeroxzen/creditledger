import Link from "next/link";
import { Mic } from "lucide-react";
import { IPhone } from "@/components/iphone";

const primaryLink =
  "inline-flex h-12 items-center rounded-full bg-accent px-7 text-[17px] font-semibold text-white transition-[transform,opacity,background-color] duration-200 ease-[cubic-bezier(0.32,0.72,0,1)] hover:bg-accent-strong active:scale-[0.96] active:opacity-80 motion-reduce:active:scale-100";
const quietLink = "inline-flex h-12 items-center px-3 text-[17px] text-accent";

export default function LandingPage() {
  return (
    <div className="enter flex flex-col items-center pt-6 text-center sm:pt-12">
      <h1 className="display max-w-[14ch] text-[44px] text-ink sm:text-[64px] lg:text-[80px]">
        Talk your business into a credit history
      </h1>
      <p className="mt-5 max-w-[34ch] text-[19px] leading-[26px] text-ink-2 sm:text-[21px] sm:leading-[28px]">
        A WhatsApp message becomes a ledger. A month of them becomes a statement.
      </p>
      <div className="mt-8 flex flex-wrap items-center justify-center gap-2">
        <Link href="/demo" className={primaryLink}>
          Try the demo
        </Link>
        <Link href="/statement" className={quietLink}>
          See a statement
        </Link>
      </div>

      <HeroPhone />

      <ul className="mt-16 grid w-full max-w-[880px] gap-4 text-left sm:grid-cols-3">
        {[
          ["No PINs, ever", "A PIN sent by mistake is blocked and never stored."],
          ["Your data", "A lender sees only the statement you share."],
          ["Delete anytime", "One message removes everything."],
        ].map(([title, body]) => (
          <li key={title} className="panel px-6 py-5">
            <h2 className="text-[17px] font-semibold tracking-[-0.02em] text-ink">{title}</h2>
            <p className="mt-1 text-ink-2">{body}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** A still of the chat: a voice note and two messages in, ledger lines out. Decorative. */
function HeroPhone() {
  return (
    <IPhone aria-hidden="true" className="mt-14 h-[560px] w-full max-w-[340px] text-left">
      <div className="flex flex-1 flex-col justify-end gap-1.5 px-3 pb-3">
        <Mine>
          <span className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-chat-send text-white">
              <Mic className="h-4 w-4" strokeWidth={2} />
            </span>
            <span className="flex h-6 items-center gap-[2px]">
              {[5, 11, 16, 9, 14, 19, 10, 6, 13, 17, 8, 12, 6, 9, 4].map((h, i) => (
                <span key={i} className="w-[2px] rounded-full bg-ink-3" style={{ height: h }} />
              ))}
            </span>
            <span className="figure text-[12px] text-ink-2">0:04</span>
          </span>
        </Mine>
        <Theirs>Recorded: sale, tomatoes, $12.00 ✅</Theirs>
        <Mine>bought stock $30 from Mbare and paid transport ZiG 150</Mine>
        <Theirs>Recorded: purchase, stock, $30.00; expense, transport, ZiG 150.00 ✅</Theirs>
        <Mine>ngithengise amaqanda $12</Mine>
        <Theirs>Kubhaliwe: ukuthengisa, eggs, $12.00 ✅</Theirs>
      </div>
    </IPhone>
  );
}

function Mine({ children }: { children: React.ReactNode }) {
  return (
    <p className="ml-auto max-w-[82%] rounded-[19px] rounded-br-[6px] bg-chat-mine px-3.5 py-2 text-[15px] leading-5 text-ink">
      {children}
    </p>
  );
}

function Theirs({ children }: { children: React.ReactNode }) {
  return (
    <p className="max-w-[82%] rounded-[19px] rounded-bl-[6px] bg-chat-theirs px-3.5 py-2 text-[15px] leading-5 text-ink">
      {children}
    </p>
  );
}
