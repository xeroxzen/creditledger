"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  FileDown,
  Mic,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { api, type DashboardSummary, type Transaction } from "@/lib/api";
import { formatMoney } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { LedgerTable } from "@/components/ledger-table";

interface Bubble {
  id: string;
  direction: "inbound" | "outbound";
  text: string;
  safety?: boolean;
  clarify?: boolean;
}

const DEMO_PHONE = "+263771000001";

const PRESETS = [
  { label: "Shona sale", text: "ndatengesa madomasi $12" },
  { label: "Multi-tx + ZiG", text: "bought stock $30 from Mbare and paid transport ZiG 150" },
  { label: "Ndebele sale", text: "ngithengise itamatisi $15" },
  { label: "Low confidence", text: "maybe 5" },
  { label: "Safety (PIN block)", text: "My EcoCash PIN is 4829" },
  { label: "Undo last", text: "undo" },
  { label: "Weekly insights", text: "week" },
  { label: "Statement PDF", text: "statement" },
];

export default function JudgeDemoPage() {
  const [bubbles, setBubbles] = useState<Bubble[]>([
    {
      id: "welcome",
      direction: "outbound",
      text: "Mauya kuBhuku! Send a text or voice note in English, Shona, or Ndebele (e.g. 'ndatengesa madomasi $12') and watch the ledger update live.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [traderId, setTraderId] = useState<string | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [highlightIds, setHighlightIds] = useState<string[]>([]);
  const [latestPdfUrl, setLatestPdfUrl] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const refreshLedger = useCallback(async (id?: string | null) => {
    let targetId = id || traderId;
    if (!targetId) {
      const traders = await api.listTraders();
      targetId = traders[0]?.id || null;
      if (targetId) setTraderId(targetId);
    }
    if (!targetId) return;
    const [sum, txs] = await Promise.all([
      api.getSummary(targetId),
      api.listTransactions(targetId),
    ]);
    setSummary(sum);
    setTransactions(txs);
  }, [traderId]);

  useEffect(() => {
    void refreshLedger();
  }, [refreshLedger]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [bubbles]);

  const sendMessage = async (textToSend: string) => {
    const trimmed = textToSend.trim();
    if (!trimmed || sending) return;

    setSending(true);
    setInput("");
    setBubbles((prev) => [
      ...prev,
      { id: `in-${Date.now()}`, direction: "inbound", text: trimmed },
    ]);

    try {
      const res = await api.sendWebChat(DEMO_PHONE, trimmed, true);
      setBubbles((prev) => [
        ...prev,
        {
          id: `out-${Date.now()}`,
          direction: "outbound",
          text: res.reply,
          safety: res.blocked_for_safety,
          clarify: res.needs_clarification,
        },
      ]);
      if (res.recorded_transaction_ids.length) {
        setHighlightIds(res.recorded_transaction_ids);
      }
      if (res.statement_id) {
        setLatestPdfUrl(api.statementPdfUrl(res.statement_id));
      }
      if (res.trader_id) {
        setTraderId(res.trader_id);
        await refreshLedger(res.trader_id);
      } else {
        await refreshLedger();
      }
    } catch (err) {
      setBubbles((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          direction: "outbound",
          text: `Error reaching API: ${err instanceof Error ? err.message : "unknown"}`,
          safety: true,
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleSimulateVoice = async () => {
    if (sending) return;
    setSending(true);
    setBubbles((prev) => [
      ...prev,
      { id: `in-${Date.now()}`, direction: "inbound", text: "🎤 [Voice note — Shona audio, 4s]" },
    ]);
    try {
      const res = await api.sendVoiceSample(DEMO_PHONE, "shona");
      setBubbles((prev) => [
        ...prev,
        { id: `out-${Date.now()}`, direction: "outbound", text: res.reply },
      ]);
      if (res.recorded_transaction_ids.length) {
        setHighlightIds(res.recorded_transaction_ids);
      }
      if (res.trader_id) {
        setTraderId(res.trader_id);
        await refreshLedger(res.trader_id);
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Judge Live Demo — WebChat + Real-Time Ledger
          </h1>
          <p className="text-sm text-slate-500">
            Uses the exact same backend pipeline as our Twilio WhatsApp Sandbox webhook (offline-safe
            demo fallback).
          </p>
        </div>
        {latestPdfUrl && (
          <a href={latestPdfUrl} target="_blank" rel="noreferrer">
            <Button>
              <FileDown className="h-4 w-4" />
              Open Generated PDF
            </Button>
          </a>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: WhatsApp / WebChat Simulator */}
        <Card className="flex h-[680px] flex-col lg:col-span-5">
          <CardHeader className="border-b border-slate-100 bg-emerald-800 text-white rounded-t-xl">
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-white">Bhuku WhatsApp Simulator</CardTitle>
                <CardDescription className="text-emerald-100">
                  Demo trader: Mai Chipo ({DEMO_PHONE} • hashed in DB)
                </CardDescription>
              </div>
              <Badge className="bg-emerald-700 text-emerald-50">
                <ShieldCheck className="mr-1 h-3 w-3" />
                Opted In
              </Badge>
            </div>
          </CardHeader>

          {/* One-click judge presets */}
          <div className="flex flex-wrap gap-1.5 border-b border-slate-100 bg-slate-50 p-3">
            {PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => void sendMessage(p.text)}
                className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-emerald-400 hover:bg-emerald-50 hover:text-emerald-800 transition-colors"
              >
                {p.label}
              </button>
            ))}
          </div>

          {/* Chat messages */}
          <div className="flex-1 space-y-3 overflow-y-auto bg-[#efeae2] p-4">
            {bubbles.map((b) => (
              <div
                key={b.id}
                className={b.direction === "inbound" ? "flex justify-end" : "flex justify-start"}
              >
                <div
                  className={
                    b.direction === "inbound"
                      ? "max-w-[85%] rounded-2xl rounded-tr-sm bg-[#d9fdd3] px-3.5 py-2 text-sm text-slate-900 shadow-sm"
                      : b.safety
                        ? "max-w-[88%] rounded-2xl rounded-tl-sm border border-rose-200 bg-rose-50 px-3.5 py-2 text-sm text-rose-900 shadow-sm"
                        : b.clarify
                          ? "max-w-[88%] rounded-2xl rounded-tl-sm border border-amber-200 bg-amber-50 px-3.5 py-2 text-sm text-amber-950 shadow-sm"
                          : "max-w-[88%] rounded-2xl rounded-tl-sm bg-white px-3.5 py-2 text-sm text-slate-800 shadow-sm"
                  }
                >
                  {b.safety && (
                    <span className="mb-1 flex items-center gap-1 text-xs font-semibold text-rose-700">
                      <ShieldAlert className="h-3.5 w-3.5" /> Safety Guard Triggered
                    </span>
                  )}
                  <p className="whitespace-pre-line">{b.text}</p>
                </div>
              </div>
            ))}
            <div ref={endRef} />
          </div>

          {/* Input bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-3 rounded-b-xl"
          >
            <Button
              type="button"
              variant="outline"
              size="icon"
              title="Simulate Shona voice note (audio discarded after transcription)"
              onClick={() => void handleSimulateVoice()}
              disabled={sending}
            >
              <Mic className="h-4 w-4 text-emerald-700" />
            </Button>
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type e.g. ndatengesa madomasi $12..."
              disabled={sending}
            />
            <Button type="submit" disabled={sending || !input.trim()}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </Card>

        {/* Right: Live Updating Ledger */}
        <div className="space-y-4 lg:col-span-7">
          <div className="grid gap-3 sm:grid-cols-3">
            <Card>
              <CardHeader className="p-4 pb-1">
                <CardDescription>30d Income (USD)</CardDescription>
                <CardTitle className="text-xl text-emerald-700">
                  {formatMoney(summary?.total_income_usd ?? 0, "USD")}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="p-4 pb-1">
                <CardDescription>30d Outflows (USD)</CardDescription>
                <CardTitle className="text-xl text-slate-900">
                  {formatMoney(summary?.total_expenses_usd ?? 0, "USD")}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="p-4 pb-1">
                <CardDescription>Net / Active Days</CardDescription>
                <CardTitle className="text-xl text-slate-900">
                  {formatMoney(summary?.net_usd ?? 0, "USD")}{" "}
                  <span className="text-xs font-normal text-slate-500">
                    ({summary?.active_trading_days ?? 0}d)
                  </span>
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card className="h-[568px] flex flex-col">
            <CardHeader className="flex flex-row items-center justify-between border-b border-slate-100 py-4">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-emerald-600" />
                  Live Structured Ledger
                </CardTitle>
                <CardDescription>
                  New entries highlight in green immediately after Bhuku replies.
                </CardDescription>
              </div>
              <Badge variant="secondary">{transactions.length} entries</Badge>
            </CardHeader>
            <CardContent className="flex-1 overflow-y-auto pt-3">
              <LedgerTable
                transactions={transactions.slice(0, 25)}
                highlightIds={highlightIds}
              />
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
