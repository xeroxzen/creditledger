"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Download } from "lucide-react";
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
import { parseApiDate, replyMeta } from "@/lib/utils";
import type { VoiceClip } from "@/lib/use-voice-recorder";
import { Button } from "@/components/ui/button";
import { LedgerTable } from "@/components/ledger-table";
import { MoneySummary } from "@/components/money-summary";
import { PhoneChat, type ChatBubble } from "@/components/phone-chat";
import { PixelLoader } from "@/components/ui/marks";

const DEMO_PHONE = "+263771000001";
const TRADER_NAME = "Mai Chipo";

/* One-tap examples shown above the keyboard. They follow the judge demo script in the README. */
const EXAMPLES = [
  "ndatengesa madomasi $12",
  "bought stock $30 from Mbare and paid transport ZiG 150",
  "maybe 5",
  "My EcoCash PIN is 4829",
  "statement",
  "undo",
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
        // Ask for the demo trader by number. An older API has no lookup, and a fresh
        // database has no such trader yet; fall back to the newest one in both cases.
        traderId = await api
          .lookupTrader(DEMO_PHONE)
          .then((t) => t.id)
          .catch(async () => (await api.listTraders())[0]?.id ?? null);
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
    <div className="enter grid gap-x-16 gap-y-10 lg:grid-cols-[390px_minmax(0,1fr)] lg:items-start">
      <PhoneChat
        className="mx-auto h-[min(760px,82dvh)] w-full max-w-[390px] lg:sticky lg:top-[84px] lg:h-[min(780px,calc(100dvh-124px))]"
        traderName={TRADER_NAME}
        bubbles={bubbles}
        waiting={waiting}
        suggestions={EXAMPLES}
        onSend={(text) => send(text)}
        onRecord={(clip) => send("", true, clip)}
        onSendSample={() => send("", true)}
        onRetry={(bubble) => void deliver(bubble)}
      />

      <section aria-labelledby="live-ledger-title" className="min-w-0">
        <div className="flex items-center justify-between gap-4">
          <h1 id="live-ledger-title" className="display text-[28px] text-ink sm:text-[34px]">
            {TRADER_NAME}
          </h1>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void downloadStatement()}
            disabled={statementBusy || ledgerState !== "ready"}
            aria-busy={statementBusy}
          >
            {statementBusy ? <PixelLoader /> : <Download className="h-4 w-4" strokeWidth={2} />}
            Statement
          </Button>
        </div>
        <p className="mt-1 h-5 text-[13px] text-ink-2" aria-live="polite">
          {statementError ? `The statement was not created. ${statementError}` : outcome}
        </p>

        {ledgerState === "loading" && (
          <div role="status" aria-label="Loading the ledger" className="mt-4 grid gap-4">
            <div className="skeleton h-[124px] !rounded-[22px]" />
            <div className="skeleton h-[420px] !rounded-[22px]" />
          </div>
        )}

        {ledgerState === "error" && (
          <div className="panel mt-4 px-6 py-6">
            <p className="text-[17px] font-semibold text-ink">The ledger could not be loaded</p>
            <p className="mt-1 max-w-md text-ink-2">
              The API at {API_URL} did not answer. Start it with <code>make dev</code> and try
              again.
            </p>
            <Button
              className="mt-5"
              onClick={() => {
                setLedgerState("loading");
                void refreshLedger();
              }}
            >
              Try again
            </Button>
          </div>
        )}

        {ledgerState === "empty" && <LedgerTable className="mt-4" transactions={[]} />}

        {ledgerState === "ready" && summary && (
          <>
            <div className="hero mt-4 rounded-[22px] px-6 py-6">
              <MoneySummary summary={summary} compact />
            </div>
            <LedgerTable
              className="mt-4"
              transactions={transactions}
              highlightIds={freshIds}
              pageSize={12}
            />
          </>
        )}
      </section>
    </div>
  );
}

