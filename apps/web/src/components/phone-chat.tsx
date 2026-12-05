"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import { ArrowUp, Check, CheckCheck, Clock, FileText, Mic, ShieldAlert } from "lucide-react";
import { cn, formatTime } from "@/lib/utils";

export interface ChatBubble {
  id: string;
  from: "trader" | "service";
  text: string;
  time: Date;
  voice?: boolean;
  /** What the service heard in a voice note, once the reply is back. */
  transcript?: string;
  status?: "sending" | "sent" | "failed";
  blocked?: boolean;
  statementUrl?: string;
  shareUrl?: string;
  earlier?: boolean;
}

/* Bar heights for the voice note waveform. Fixed so the server and browser render the same. */
const WAVEFORM = [
  5, 9, 14, 8, 12, 18, 11, 6, 13, 17, 9, 15, 20, 12, 7, 10, 16, 9, 5, 11, 14, 8, 12, 6, 9, 4, 7, 5,
];

function VoiceNote({ transcript }: { transcript?: string }) {
  return (
    <div>
      <div className="flex items-center gap-2.5">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent text-white">
          <Mic className="h-4 w-4" strokeWidth={2} />
        </span>
        <span className="flex h-6 items-center gap-[2px]" aria-hidden="true">
          {WAVEFORM.map((h, i) => (
            <span key={i} className="w-[2px] rounded-full bg-ink-3" style={{ height: h }} />
          ))}
        </span>
        <span className="figure text-[12px] text-ink-2">0:04</span>
      </div>
      <p className="mt-1.5 text-[12px] leading-4 text-ink-2">
        {transcript ? (
          <>
            Heard as <span className="text-ink">{transcript}</span>
          </>
        ) : (
          "Sample voice note in Shona"
        )}
      </p>
    </div>
  );
}

function Bubble({ bubble, onRetry }: { bubble: ChatBubble; onRetry: (b: ChatBubble) => void }) {
  const mine = bubble.from === "trader";
  return (
    <li className={cn("bubble-in flex", mine ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[84%] rounded-[14px] px-3 pb-1.5 pt-2 text-[14.5px] leading-[20px] text-ink shadow-[0_1px_0.5px_rgba(28,38,33,0.13)]",
          mine ? "rounded-tr-[4px] bg-chat-mine" : "rounded-tl-[4px] bg-surface",
        )}
      >
        {bubble.blocked && (
          <p className="mb-1 flex items-center gap-1.5 text-[12px] font-medium leading-4 text-out">
            <ShieldAlert className="h-3.5 w-3.5" strokeWidth={2} />
            Blocked before saving
          </p>
        )}

        {bubble.voice ? (
          <VoiceNote transcript={bubble.transcript} />
        ) : (
          <p className="whitespace-pre-line [overflow-wrap:anywhere]">{bubble.text}</p>
        )}

        {bubble.statementUrl && (
          <a
            href={bubble.statementUrl}
            target="_blank"
            rel="noreferrer"
            className="mt-2 flex items-center gap-2.5 rounded-[8px] bg-wash px-2.5 py-2 transition-colors duration-150 hover:bg-line"
          >
            <FileText className="h-5 w-5 shrink-0 text-out" strokeWidth={1.5} />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[13.5px] font-medium leading-[18px]">
                Monthly statement
              </span>
              <span className="block text-[12px] leading-4 text-ink-2">PDF, tap to open</span>
            </span>
          </a>
        )}

        <p className="mt-0.5 flex items-center justify-end gap-1 text-[11px] leading-4 text-ink-3">
          {bubble.status === "failed" ? (
            <button
              type="button"
              className="font-medium text-out underline underline-offset-2"
              onClick={() => onRetry(bubble)}
            >
              Not delivered. Send again
            </button>
          ) : (
            <>
              <span className="figure">{formatTime(bubble.time)}</span>
              {mine &&
                (bubble.status === "sending" ? (
                  <Clock className="h-3 w-3" strokeWidth={2} aria-label="Sending" />
                ) : bubble.earlier ? (
                  <Check className="h-3.5 w-3.5" strokeWidth={2} aria-label="Sent" />
                ) : (
                  <CheckCheck className="h-3.5 w-3.5 text-accent" strokeWidth={2} aria-label="Read" />
                ))}
            </>
          )}
        </p>
      </div>
    </li>
  );
}

export function PhoneChat({
  bubbles,
  waiting,
  onSend,
  onSendVoice,
  onRetry,
  traderName,
  className,
}: {
  bubbles: ChatBubble[];
  waiting: boolean;
  onSend: (text: string) => void;
  onSendVoice: () => void;
  onRetry: (bubble: ChatBubble) => void;
  traderName: string;
  className?: string;
}) {
  const [draft, setDraft] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({ top: el.scrollHeight, behavior: reduced ? "auto" : "smooth" });
  }, [bubbles, waiting]);

  const firstRecent = bubbles.findIndex((b) => !b.earlier);
  const hasText = draft.trim().length > 0;

  return (
    <section
      aria-label={`${traderName}'s chat with Creditledger`}
      className={cn(
        "flex min-h-0 flex-col overflow-hidden rounded-phone border-[6px] border-ink bg-chat-wall",
        className,
      )}
    >
      <header className="flex items-center gap-3 bg-accent-strong px-4 py-2.5 text-white">
        <span
          aria-hidden="true"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/15 font-serif text-[18px] leading-none"
        >
          C
        </span>
        <div className="min-w-0">
          <p className="truncate text-[15px] font-medium leading-5">Creditledger</p>
          <p className="truncate text-[12px] leading-4 text-white/75">
            {waiting ? "typing" : `Chat on ${traderName}'s phone`}
          </p>
        </div>
      </header>

      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-3">
        <ul className="flex flex-col gap-1.5" aria-live="polite">
          {bubbles[0]?.earlier && (
            <li className="mb-1.5 flex justify-center" aria-hidden="true">
              <span className="rounded-[7px] bg-surface/90 px-2.5 py-1 text-[11.5px] leading-4 text-ink-2 shadow-[0_1px_0.5px_rgba(28,38,33,0.1)]">
                Earlier
              </span>
            </li>
          )}
          {bubbles.map((bubble, index) => (
            <Fragment key={bubble.id}>
              {index === firstRecent && (
                <li className="my-1.5 flex justify-center" aria-hidden="true">
                  <span className="rounded-[7px] bg-surface/90 px-2.5 py-1 text-[11.5px] leading-4 text-ink-2 shadow-[0_1px_0.5px_rgba(28,38,33,0.1)]">
                    {firstRecent > 0 ? "Now" : "Today"}
                  </span>
                </li>
              )}
              <Bubble bubble={bubble} onRetry={onRetry} />
            </Fragment>
          ))}
          {waiting && (
            <li className="bubble-in flex justify-start">
              <span
                role="status"
                aria-label="Creditledger is typing"
                className="flex items-center gap-1 rounded-[14px] rounded-tl-[4px] bg-surface px-3.5 py-3 shadow-[0_1px_0.5px_rgba(28,38,33,0.13)]"
              >
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    className="h-1.5 w-1.5 rounded-full bg-ink-3 motion-safe:animate-[typing_1.2s_ease-in-out_infinite]"
                    style={{ animationDelay: `${i * 160}ms` }}
                  />
                ))}
              </span>
            </li>
          )}
        </ul>
      </div>

      <form
        className="flex items-center gap-2 bg-chat-wall px-2.5 pb-2.5 pt-1.5"
        onSubmit={(e) => {
          e.preventDefault();
          if (!hasText || waiting) return;
          onSend(draft);
          setDraft("");
        }}
      >
        <label className="sr-only" htmlFor="chat-draft">
          Message
        </label>
        <input
          id="chat-draft"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Message"
          autoComplete="off"
          enterKeyHint="send"
          className="h-11 min-w-0 flex-1 rounded-full bg-surface px-4 text-base text-ink placeholder:text-ink-3 sm:text-[15px]"
        />
        {hasText ? (
          <button
            type="submit"
            disabled={waiting}
            aria-label="Send message"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-accent text-white transition-transform duration-150 active:scale-[0.97] disabled:opacity-60"
          >
            <ArrowUp className="h-5 w-5" strokeWidth={2} />
          </button>
        ) : (
          <button
            type="button"
            disabled={waiting}
            onClick={onSendVoice}
            aria-label="Send a sample voice note in Shona"
            title="Send a sample voice note in Shona"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-accent text-white transition-transform duration-150 active:scale-[0.97] disabled:opacity-60"
          >
            <Mic className="h-5 w-5" strokeWidth={2} />
          </button>
        )}
      </form>
    </section>
  );
}
