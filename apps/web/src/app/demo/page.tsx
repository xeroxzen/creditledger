"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Check, Download, Mic } from "lucide-react";
import {
  api,
  API_URL,
  ApiError,
  saveFile,
  timed,
  type DashboardSummary,
  type Transaction,
  type WebChatResponse,
} from "@/lib/api";
import { cn, dailySeries, parseApiDate, replyMeta } from "@/lib/utils";
import type { VoiceClip } from "@/lib/use-voice-recorder";
import { CashflowChart } from "@/components/cashflow-chart";
import { Button } from "@/components/ui/button";
import { LedgerTable } from "@/components/ledger-table";
import { MoneySummary } from "@/components/money-summary";
import { PhoneChat, type ChatBubble } from "@/components/phone-chat";
import { PixelLoader } from "@/components/ui/marks";

const DEMO_PHONE = "+263771000001";
const TRADER_NAME = "Mai Chipo";

interface Step {
  id: string;
  label: string;
  text: string;
  voice?: boolean;
}

/* The numbered steps follow the judge demo script in the README, in order. */
const SCRIPT: Step[] = [
  { id: "shona", label: "A sale, in Shona", text: "ndatengesa madomasi $12" },
  {
    id: "multi",
    label: "Two entries in one message",
    text: "bought stock $30 from Mbare and paid transport ZiG 150",
  },
  { id: "unclear", label: "An unclear message", text: "maybe 5" },
  { id: "pin", label: "A PIN sent by mistake", text: "My EcoCash PIN is 4829" },
  { id: "statement", label: "Ask for the statement", text: "statement" },
];

const EXTRAS: Step[] = [
  { id: "voice", label: "Voice note, in Shona", text: "", voice: true },
  { id: "ndebele", label: "A sale, in Ndebele", text: "ngithengise itamatisi $15" },
  { id: "undo", label: "Undo the last entry", text: "undo" },
  { id: "week", label: "This week's insights", text: "week" },
];

const WELCOME: ChatBubble = {
  id: "welcome",
  from: "service",
  time: new Date(0),
  text: "Mauya. Write to me the way you would on WhatsApp, in English, Shona or Ndebele. For example: ndatengesa madomasi $12",
};

type LedgerState = "loading" | "ready" | "empty" | "error";

function describeOutcome(res: WebChatResponse, removed: number): string {
  if (res.blocked_for_safety) return "Blocked by the safety guard, so nothing was stored";
  if (res.needs_clarification) return "The message was unclear, so nothing was recorded";
  const count = res.recorded_transaction_ids.length;
  if (count === 1) return "1 entry recorded";
  if (count > 1) return `${count} entries recorded from one message`;
  if (res.statement_id) return "Monthly statement created";
  if (removed === 1) return "1 entry removed";
  if (removed > 1) return `${removed} entries removed`;
  return "Replied, and the ledger did not change";
}

/* The reply carries a server path for the lender link. The chat shows a file card instead. */
function replyText(res: WebChatResponse): string {
  if (!res.share_token) return res.reply;
  return res.reply
    .split("\n")
    .filter((line) => !line.includes("/api/statements/share/"))
    .join("\n");
}

let bubbleCount = 0;
const nextId = (prefix: string) => `${prefix}-${Date.now()}-${(bubbleCount += 1)}`;

export default function LiveDemoPage() {
  const [bubbles, setBubbles] = useState<ChatBubble[]>([]);
  const [waiting, setWaiting] = useState(false);
  const [done, setDone] = useState<string[]>([]);
  const [outcome, setOutcome] = useState<string | null>(null);

  const [ledgerState, setLedgerState] = useState<LedgerState>("loading");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [freshIds, setFreshIds] = useState<string[]>([]);
  const [provider, setProvider] = useState<string | null>(null);
  const [statementBusy, setStatementBusy] = useState(false);
  const [statementError, setStatementError] = useState<string | null>(null);
  const traderIdRef = useRef<string | null>(null);
  const entryCountRef = useRef(0);
  /* Recordings stay in memory, keyed by bubble, so a failed upload can be sent again. */
  const clipsRef = useRef(new Map<string, { blob: Blob; url: string }>());

  useEffect(() => {
    const clips = clipsRef.current;
    return () => {
      clips.forEach((clip) => URL.revokeObjectURL(clip.url));
      clips.clear();
    };
  }, []);

  const refreshLedger = useCallback(async (knownId?: string | null) => {
    try {
      let traderId = knownId ?? traderIdRef.current;
      if (!traderId) {
        const traders = await api.listTraders();
        traderId = traders[0]?.id ?? null;
      }
      if (!traderId) {
        setLedgerState("empty");
        return null;
      }
      traderIdRef.current = traderId;
      const [sum, txs] = await Promise.all([
        api.getSummary(traderId),
        api.listTransactions(traderId),
      ]);
      setSummary(sum);
      setTransactions(txs);
      entryCountRef.current = txs.length;
      setLedgerState("ready");
      return traderId;
    } catch {
      setLedgerState("error");
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      api
        .health()
        .then((h) => !cancelled && setProvider(h.llm_provider))
        .catch(() => undefined);
      const traderId = await refreshLedger();
      let earlier: ChatBubble[] = [];
      if (traderId) {
        try {
          const messages = await api.listMessages(traderId);
          earlier = messages.slice(-4).map((m) => ({
            id: m.id,
            from: m.direction === "inbound" ? "trader" : "service",
            text: m.raw_text,
            time: parseApiDate(m.created_at),
            voice: m.was_voice_note,
            transcript: m.was_voice_note ? m.raw_text : undefined,
            status: "sent",
            earlier: true,
          }));
        } catch {
          earlier = [];
        }
      }
      if (cancelled) return;
      setBubbles((current) => {
        // History may arrive twice (a remount, or a hot reload); never show a message twice.
        const seen = new Set(current.map((b) => b.id));
        const older = earlier.filter((b) => !seen.has(b.id));
        const needsWelcome = !older.length && !current.some((b) => b.id === WELCOME.id);
        return [...older, ...(needsWelcome ? [{ ...WELCOME, time: new Date() }] : []), ...current];
      });
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshLedger]);

  const patchBubble = (id: string, changes: Partial<ChatBubble>) =>
    setBubbles((list) => list.map((b) => (b.id === id ? { ...b, ...changes } : b)));

  const deliver = async (bubble: ChatBubble) => {
    setWaiting(true);
    patchBubble(bubble.id, { status: "sending" });
    try {
      const clip = clipsRef.current.get(bubble.id);
      const { res, elapsedMs } = await timed(() =>
        clip
          ? api.sendVoiceNote(DEMO_PHONE, clip.blob)
          : bubble.voice
            ? api.sendVoiceSample(DEMO_PHONE, "shona")
            : api.sendWebChat(DEMO_PHONE, bubble.text, true),
      );

      let transcript: string | undefined;
      if (bubble.voice && res.trader_id) {
        try {
          const messages = await api.listMessages(res.trader_id);
          transcript = messages
            .filter((m) => m.direction === "inbound" && m.was_voice_note)
            .pop()?.raw_text;
        } catch {
          transcript = undefined;
        }
      }

      patchBubble(bubble.id, { status: "sent", transcript });
      setBubbles((list) => [
        ...list,
        {
          id: nextId("reply"),
          from: "service",
          text: replyText(res),
          time: new Date(),
          blocked: res.blocked_for_safety,
          meta: replyMeta({
            model: res.model,
            provider,
            latencyMs: res.latency_ms,
            elapsedMs,
          }),
          statementUrl: res.statement_id ? api.statementPdfUrl(res.statement_id) : undefined,
        },
      ]);
      setFreshIds(res.recorded_transaction_ids);
      const before = entryCountRef.current;
      await refreshLedger(res.trader_id);
      setOutcome(describeOutcome(res, Math.max(0, before - entryCountRef.current)));
    } catch (err) {
      patchBubble(bubble.id, { status: "failed" });
      setOutcome(
        err instanceof ApiError && err.unreachable
          ? `The API at ${API_URL} did not answer`
          : "The message could not be processed",
      );
    } finally {
      setWaiting(false);
    }
  };

  const send = (text: string, voice = false, clip?: VoiceClip) => {
    const trimmed = text.trim();
    if (waiting || (!voice && !trimmed)) return;
    const id = nextId("msg");
    const audioUrl = clip ? URL.createObjectURL(clip.blob) : undefined;
    if (clip && audioUrl) clipsRef.current.set(id, { blob: clip.blob, url: audioUrl });
    const bubble: ChatBubble = {
      id,
      from: "trader",
      text: trimmed,
      time: new Date(),
      voice,
      status: "sending",
      audioUrl,
      durationMs: clip?.durationMs,
    };
    setBubbles((list) => [...list, bubble]);
    void deliver(bubble);
  };

  const runStep = (step: Step) => {
    if (waiting) return;
    setDone((list) => (list.includes(step.id) ? list : [...list, step.id]));
    send(step.text, step.voice);
  };

  const usdSeries = useMemo(() => dailySeries(transactions, "USD", 14), [transactions]);
  const zigSeries = useMemo(() => dailySeries(transactions, "ZiG", 14), [transactions]);

  const downloadStatement = async () => {
    const traderId = traderIdRef.current;
    if (!traderId) return;
    setStatementBusy(true);
    setStatementError(null);
    try {
      const created = await api.createStatement(traderId);
      saveFile(api.statementPdfUrl(created.id));
    } catch (err) {
      setStatementError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setStatementBusy(false);
    }
  };

  return (
    <div className="enter">
      <header className="grid gap-x-12 gap-y-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-end">
        <div>
          <p className="kicker">
            {provider === "mock" ? "Live demo, running offline" : "Live demo"}
          </p>
          <h1 className="display mt-4 text-[40px] text-ink sm:text-[56px]">
            <span className="reveal">
              <span>Every message she sends</span>
            </span>
            <span className="reveal" style={{ ["--d" as string]: "80ms" }}>
              <span>
                becomes a <span className="text-accent">ledger entry</span>
              </span>
            </span>
          </h1>
        </div>
        <p className="max-w-[56ch] text-[15px] leading-6 text-ink-2">
          The phone is {TRADER_NAME}&rsquo;s chat with Creditledger. Each message goes through the
          same steps as a real WhatsApp message, and her ledger beside it updates when the reply
          arrives.
          {provider === "mock" &&
            " This demo runs on a built-in offline model, so it works without the internet."}
        </p>
      </header>

      <div className="mt-10 grid gap-x-10 gap-y-8 lg:grid-cols-[224px_minmax(0,372px)_minmax(0,1fr)] lg:items-start">
        <nav aria-label="Demo script" className="min-w-0">
          <h2 className="mono-label">Demo script</h2>
          <p className="mt-1 text-[13px] text-ink-2">Each step sends the message for you</p>
          <ol className="mt-3 flex flex-wrap gap-2 lg:-mx-2 lg:flex-col lg:gap-0">
            {SCRIPT.map((step, index) => (
              <ScriptButton
                key={step.id}
                step={step}
                marker={String(index + 1)}
                done={done.includes(step.id)}
                disabled={waiting}
                onRun={runStep}
              />
            ))}
          </ol>
          <h3 className="mono-label mt-5 lg:mt-6">More to try</h3>
          <ul className="mt-2 flex flex-wrap gap-2 lg:-mx-2 lg:flex-col lg:gap-0">
            {EXTRAS.map((step) => (
              <ScriptButton
                key={step.id}
                step={step}
                done={done.includes(step.id)}
                disabled={waiting}
                onRun={runStep}
              />
            ))}
          </ul>
        </nav>

        <PhoneChat
          className="h-[min(640px,78dvh)] w-full max-w-[420px] justify-self-center lg:h-[max(540px,calc(100dvh-350px))] lg:max-w-none"
          traderName={TRADER_NAME}
          bubbles={bubbles}
          waiting={waiting}
          onSend={(text) => send(text)}
          onRecord={(clip) => send("", true, clip)}
          onSendSample={() => send("", true)}
          onRetry={(bubble) => void deliver(bubble)}
        />

        <section
          aria-labelledby="live-ledger-title"
          className="flex min-w-0 flex-col lg:h-[max(540px,calc(100dvh-350px))]"
        >
          <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
            <div className="min-w-0">
              <h2 id="live-ledger-title" className="mono-label">
                {TRADER_NAME}&rsquo;s ledger
              </h2>
              <p className="mt-1 text-[13px] text-ink-2" aria-live="polite">
                {outcome ? `Last message: ${outcome}` : "Last 30 days, updated after every message"}
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void downloadStatement()}
              disabled={statementBusy || ledgerState !== "ready"}
              aria-busy={statementBusy}
            >
              {statementBusy ? <PixelLoader /> : <Download className="h-4 w-4" strokeWidth={1.5} />}
              Download statement (PDF)
            </Button>
          </div>
          {statementError && (
            <p role="alert" className="mt-2 text-[13px] text-out">
              The statement was not created. {statementError}
            </p>
          )}

          {ledgerState === "loading" && (
            <div
              role="status"
              aria-label="Loading the ledger"
              className="mt-3 border-t border-line pt-4"
            >
              <div className="grid grid-cols-2 gap-6">
                <div className="skeleton h-20" />
                <div className="skeleton h-20" />
              </div>
              <div className="mt-6 space-y-2">
                {Array.from({ length: 7 }, (_, i) => (
                  <div key={i} className="skeleton h-9" />
                ))}
              </div>
            </div>
          )}

          {ledgerState === "error" && (
            <div className="mt-3 border-t border-line-strong pt-4">
              <p className="text-ink">The ledger could not be loaded</p>
              <p className="mt-1 max-w-md text-ink-2">
                The API at <span className="figure text-ink">{API_URL}</span> did not answer. Start
                it with <span className="figure text-ink">make dev</span> and try again. Nothing
                here needs the internet.
              </p>
              <Button
                className="mt-4"
                onClick={() => {
                  setLedgerState("loading");
                  void refreshLedger();
                }}
              >
                Try again
              </Button>
            </div>
          )}

          {ledgerState === "empty" && <LedgerTable className="mt-3" transactions={[]} />}

          {ledgerState === "ready" && summary && (
            <>
              <div className="hero mt-4 rounded-[16px] px-5 py-5">
                <MoneySummary summary={summary} compact />
              </div>
              <div className="mt-4 grid gap-6 sm:grid-cols-2">
                <CashflowChart points={usdSeries} currency="USD" title="US dollars" />
                <CashflowChart points={zigSeries} currency="ZiG" title="ZiG" />
              </div>
              <LedgerTable
                className="mt-5 min-h-0 lg:flex-1"
                heading={`${TRADER_NAME}'s market stall`}
                transactions={transactions}
                highlightIds={freshIds}
                pageSize={20}
              />
            </>
          )}
        </section>
      </div>
    </div>
  );
}

function ScriptButton({
  step,
  marker,
  done,
  disabled,
  onRun,
}: {
  step: Step;
  marker?: string;
  done: boolean;
  disabled: boolean;
  onRun: (step: Step) => void;
}) {
  return (
    <li>
      <button
        type="button"
        disabled={disabled}
        onClick={() => onRun(step)}
        className={cn(
          "flex min-h-11 w-full items-center gap-2 rounded-full bg-wash px-3.5 py-1.5 text-left transition-[background-color,transform] duration-150 hover:bg-line active:scale-[0.97] disabled:opacity-60",
          "lg:items-start lg:gap-2.5 lg:rounded-control lg:bg-transparent lg:px-2 lg:py-2.5 lg:hover:bg-wash lg:active:scale-100",
        )}
      >
        <span
          className={cn(
            "figure flex h-6 w-6 shrink-0 items-center justify-center rounded-[5px] text-[12px]",
            done ? "bg-accent text-onaccent" : marker ? "bg-ink text-canvas" : "text-ink-3",
          )}
        >
          {done ? (
            <Check className="h-4 w-4" strokeWidth={2} aria-label="Sent" />
          ) : step.voice ? (
            <Mic className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          ) : (
            (marker ?? "+")
          )}
        </span>
        <span className="min-w-0">
          <span className="block text-ink">{step.label}</span>
          {step.text && (
            <span className="figure hidden break-words text-[12px] leading-[17px] text-ink-2 lg:block">
              {step.text}
            </span>
          )}
        </span>
      </button>
    </li>
  );
}
