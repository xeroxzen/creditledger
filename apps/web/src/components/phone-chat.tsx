"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Check,
  CheckCheck,
  Clock,
  FileText,
  Mic,
  Pause,
  Play,
  ShieldAlert,
  Square,
  Trash2,
} from "lucide-react";
import { cn, formatClock, formatTime } from "@/lib/utils";
import { useVoiceRecorder, type VoiceClip } from "@/lib/use-voice-recorder";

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
  /** A recording made in this browser, played back from memory. */
  audioUrl?: string;
  durationMs?: number;
  /** Which model answered and how long it took. */
  meta?: string;
}

/* Bar heights for the voice note waveform. Fixed so the server and browser render the same. */
const WAVEFORM = [
  5, 9, 14, 8, 12, 18, 11, 6, 13, 17, 9, 15, 20, 12, 7, 10, 16, 9, 5, 11, 14, 8, 12, 6, 9, 4, 7, 5,
];

function PlayButton({ url }: { url: string }) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);

  const toggle = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (playing) {
      audio.pause();
      return;
    }
    audio.currentTime = 0;
    audio.play().catch(() => setPlaying(false));
  };

  return (
    <>
      <audio
        ref={audioRef}
        src={url}
        preload="metadata"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
      />
      <button
        type="button"
        onClick={toggle}
        aria-label={playing ? "Pause voice note" : "Play voice note"}
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-chat-send text-white transition-transform duration-150 active:scale-[0.95]"
      >
        {playing ? (
          <Pause className="h-4 w-4" strokeWidth={2} />
        ) : (
          <Play className="ml-0.5 h-4 w-4" strokeWidth={2} />
        )}
      </button>
    </>
  );
}

function VoiceNote({ bubble }: { bubble: ChatBubble }) {
  const length = bubble.durationMs ? formatClock(bubble.durationMs / 1000) : "0:04";
  return (
    <div>
      <div className="flex items-center gap-2.5">
        {bubble.audioUrl ? (
          <PlayButton url={bubble.audioUrl} />
        ) : (
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-chat-send text-white">
            <Mic className="h-4 w-4" strokeWidth={2} />
          </span>
        )}
        <span className="flex h-6 items-center gap-[2px]" aria-hidden="true">
          {WAVEFORM.map((h, i) => (
            <span key={i} className="w-[2px] rounded-full bg-ink-3" style={{ height: h }} />
          ))}
        </span>
        <span className="figure text-[12px] text-ink-2">{length}</span>
      </div>
      <p className="mt-1.5 text-[12px] leading-4 text-ink-2">
        {bubble.transcript ? (
          <>
            Heard as <span className="text-ink">{bubble.transcript}</span>
          </>
        ) : bubble.audioUrl ? (
          bubble.status === "sending" ? (
            "Listening"
          ) : (
            "Voice note"
          )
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
          "max-w-[84%] rounded-[14px] px-3 pb-1.5 pt-2 text-[14.5px] leading-[20px] text-ink shadow-[0_1px_0.5px_rgba(22,20,15,0.13)]",
          mine ? "rounded-tr-[4px] bg-chat-mine" : "rounded-tl-[4px] bg-chat-theirs",
        )}
      >
        {bubble.blocked && (
          <p className="mb-1 flex items-center gap-1.5 text-[12px] font-medium leading-4 text-out">
            <ShieldAlert className="h-3.5 w-3.5" strokeWidth={2} />
            Blocked before saving
          </p>
        )}

        {bubble.voice ? (
          <VoiceNote bubble={bubble} />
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

        {bubble.meta && (
          <p className="figure mt-1.5 inline-flex rounded-[5px] bg-wash px-1.5 py-0.5 text-[10.5px] leading-[14px] text-ink-2">
            {bubble.meta}
          </p>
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
                  <CheckCheck
                    className="h-3.5 w-3.5 text-[#53bdeb]"
                    strokeWidth={2}
                    aria-label="Read"
                  />
                ))}
            </>
          )}
        </p>
      </div>
    </li>
  );
}

const ROUND_BUTTON =
  "flex h-11 w-11 shrink-0 items-center justify-center rounded-full transition-transform duration-150 active:scale-[0.97] disabled:opacity-60 motion-reduce:active:scale-100";

function Composer({
  waiting,
  onSend,
  onRecord,
  onSendSample,
}: {
  waiting: boolean;
  onSend: (text: string) => void;
  onRecord: (clip: VoiceClip) => void;
  onSendSample: () => void;
}) {
  const [draft, setDraft] = useState("");
  const recorder = useVoiceRecorder(onRecord);
  const hasText = draft.trim().length > 0;
  const recording = recorder.status === "recording";

  const pressMic = () => {
    if (recorder.status === "unsupported") onSendSample();
    else void recorder.start();
  };

  return (
    <div className="bg-chat-wall px-3 pb-4 pt-1.5">
      {recorder.error && (
        <p
          role="alert"
          className="mb-2 rounded-[8px] bg-chat-bar px-3 py-2 text-[12.5px] leading-[18px] text-out"
        >
          {recorder.error}{" "}
          <button
            type="button"
            className="font-medium underline underline-offset-2"
            onClick={onSendSample}
          >
            Send the sample instead
          </button>
        </p>
      )}
      {recording ? (
        <div
          className="flex items-center gap-2"
          onKeyDown={(e) => {
            if (e.key === "Escape") recorder.cancel();
          }}
        >
          <button
            type="button"
            onClick={recorder.cancel}
            aria-label="Discard recording"
            className={cn(ROUND_BUTTON, "bg-chat-bar text-ink-2")}
          >
            <Trash2 className="h-5 w-5" strokeWidth={1.75} />
          </button>
          <p
            className="flex h-11 min-w-0 flex-1 items-center gap-2.5 rounded-full bg-chat-bar px-4"
            role="status"
          >
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full bg-out motion-safe:animate-pulse"
              aria-hidden="true"
            />
            <span className="figure text-[15px] text-ink">{formatClock(recorder.seconds)}</span>
            <span className="truncate text-[13px] text-ink-2">Recording. Tap stop to send</span>
          </p>
          <button
            type="button"
            autoFocus
            onClick={recorder.stop}
            aria-label="Stop and send voice note"
            className={cn(ROUND_BUTTON, "bg-chat-send text-white")}
          >
            <Square className="h-4 w-4 fill-current" strokeWidth={2} />
          </button>
        </div>
      ) : (
        <form
          className="flex items-center gap-2"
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
            className="h-11 min-w-0 flex-1 rounded-full bg-chat-bar px-4 text-base text-ink placeholder:text-ink-3 sm:text-[15px]"
          />
          {hasText ? (
            <button
              type="submit"
              disabled={waiting}
              aria-label="Send message"
              className={cn(ROUND_BUTTON, "bg-chat-send text-white")}
            >
              <ArrowUp className="h-5 w-5" strokeWidth={2} />
            </button>
          ) : (
            <MicButton status={recorder.status} disabled={waiting} onPress={pressMic} />
          )}
        </form>
      )}
    </div>
  );
}

function MicButton({
  status,
  disabled,
  onPress,
}: {
  status: ReturnType<typeof useVoiceRecorder>["status"];
  disabled: boolean;
  onPress: () => void;
}) {
  const label =
    status === "unsupported"
      ? "This browser cannot record. Send a sample voice note in Shona"
      : "Record a voice note";
  return (
    <button
      type="button"
      disabled={disabled || status === "starting" || status === "unknown"}
      onClick={onPress}
      aria-label={label}
      title={label}
      className={cn(ROUND_BUTTON, "bg-chat-send text-white")}
    >
      <Mic className="h-5 w-5" strokeWidth={2} />
    </button>
  );
}

export function PhoneChat({
  bubbles,
  waiting,
  onSend,
  onRecord,
  onSendSample,
  onRetry,
  traderName,
  className,
}: {
  bubbles: ChatBubble[];
  waiting: boolean;
  onSend: (text: string) => void;
  onRecord: (clip: VoiceClip) => void;
  onSendSample: () => void;
  onRetry: (bubble: ChatBubble) => void;
  traderName: string;
  className?: string;
}) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({ top: el.scrollHeight, behavior: reduced ? "auto" : "smooth" });
  }, [bubbles, waiting]);

  const firstRecent = bubbles.findIndex((b) => !b.earlier);

  return (
    <section
      aria-label={`${traderName}'s chat with Creditledger`}
      className={cn(
        "flex min-h-0 flex-col overflow-hidden ios rounded-phone bg-chat-wall shadow-[0_0_0_9px_#16140f,0_0_0_10px_rgba(22,20,15,0.25),0_40px_70px_-30px_rgba(22,20,15,0.45)]",
        className,
      )}
    >
      <header className="flex items-center gap-3 bg-chat-bar px-4 pb-2.5 pt-4 text-ink">
        <span
          aria-hidden="true"
          className="display flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-[17px] text-onaccent"
        >
          C
        </span>
        <div className="min-w-0">
          <p className="truncate text-[15px] font-medium leading-5">Creditledger</p>
          <p className="truncate text-[12px] leading-4 text-ink-2">
            {waiting ? "typing" : `Chat on ${traderName}'s phone`}
          </p>
        </div>
      </header>

      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-3">
        <ul className="flex flex-col gap-1.5" aria-live="polite">
          {bubbles[0]?.earlier && <DayChip label="Earlier" className="mb-1.5" />}
          {bubbles.map((bubble, index) => (
            <Fragment key={bubble.id}>
              {index === firstRecent && (
                <DayChip label={firstRecent > 0 ? "Now" : "Today"} className="my-1.5" />
              )}
              <Bubble bubble={bubble} onRetry={onRetry} />
            </Fragment>
          ))}
          {waiting && <TypingDots />}
        </ul>
      </div>

      <Composer waiting={waiting} onSend={onSend} onRecord={onRecord} onSendSample={onSendSample} />
    </section>
  );
}

function DayChip({ label, className }: { label: string; className: string }) {
  return (
    <li className={cn("flex justify-center", className)} aria-hidden="true">
      <span className="rounded-[7px] bg-chat-bar px-2.5 py-1 text-[11.5px] leading-4 text-ink-2">
        {label}
      </span>
    </li>
  );
}

function TypingDots() {
  return (
    <li className="bubble-in flex justify-start">
      <span
        role="status"
        aria-label="Creditledger is typing"
        className="flex items-center gap-1 rounded-[14px] rounded-tl-[4px] bg-chat-theirs px-3.5 py-3"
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
  );
}
