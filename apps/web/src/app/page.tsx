"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowDownRight,
  ArrowUpRight,
  CalendarCheck2,
  FileDown,
  MessageSquareText,
  RefreshCw,
  Share2,
  Sparkles,
  Wallet,
} from "lucide-react";
import { api, type DashboardSummary, type Statement, type Trader, type Transaction } from "@/lib/api";
import { formatMoney } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { CashflowChart } from "@/components/cashflow-chart";
import { LedgerTable } from "@/components/ledger-table";

export default function DashboardPage() {
  const [traders, setTraders] = useState<Trader[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [latestStmt, setLatestStmt] = useState<Statement | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [generatingPdf, setGeneratingPdf] = useState(false);

  const loadData = useCallback(async (preferredId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listTraders();
      setTraders(list);
      const targetId = preferredId || selectedId || list[0]?.id;
      if (!targetId) {
        setSummary(null);
        setTransactions([]);
        return;
      }
      setSelectedId(targetId);
      const [sum, txs] = await Promise.all([
        api.getSummary(targetId),
        api.listTransactions(targetId),
      ]);
      setSummary(sum);
      setTransactions(txs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to connect to Bhuku API");
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleGenerateStatement = async () => {
    if (!selectedId) return;
    setGeneratingPdf(true);
    try {
      const stmt = await api.createStatement(selectedId);
      setLatestStmt(stmt);
      window.open(api.statementPdfUrl(stmt.id), "_blank");
    } finally {
      setGeneratingPdf(false);
    }
  };

  const handleDeleteTx = async (txId: string) => {
    await api.deleteTransaction(txId);
    await loadData(selectedId);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            {summary?.trader.name || "Trader Ledger Dashboard"}
          </h1>
          <p className="text-sm text-slate-500">
            Structured cashflow history from WhatsApp &amp; WebChat messages.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {traders.length > 1 && (
            <select
              value={selectedId}
              onChange={(e) => void loadData(e.target.value)}
              className="h-10 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-800"
            >
              {traders.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          )}
          <Button variant="outline" onClick={() => void loadData(selectedId)}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          <Button onClick={handleGenerateStatement} disabled={!selectedId || generatingPdf}>
            <FileDown className="h-4 w-4" />
            {generatingPdf ? "Generating..." : "Download Monthly PDF"}
          </Button>
          <Link href="/demo">
            <Button variant="secondary">
              <MessageSquareText className="h-4 w-4" />
              Open Judge Demo
            </Button>
          </Link>
        </div>
      </div>

      {error && (
        <Card className="border-amber-200 bg-amber-50">
          <CardContent className="p-4 text-sm text-amber-900">
            Could not reach the Bhuku API ({error}). Make sure the backend is running via{" "}
            <code className="rounded bg-amber-100 px-1.5 py-0.5 font-mono text-xs">make dev</code>{" "}
            and seeded via{" "}
            <code className="rounded bg-amber-100 px-1.5 py-0.5 font-mono text-xs">make seed</code>.
          </CardContent>
        </Card>
      )}

      {latestStmt && (
        <Card className="border-emerald-200 bg-emerald-50/70">
          <CardContent className="flex flex-col justify-between gap-2 p-4 sm:flex-row sm:items-center">
            <div className="text-sm text-emerald-900">
              <strong>Expiring Lender Share Link Ready:</strong>{" "}
              <a
                href={api.sharedPdfUrl(latestStmt.share_token)}
                target="_blank"
                rel="noreferrer"
                className="underline"
              >
                {api.sharedPdfUrl(latestStmt.share_token)}
              </a>
            </div>
            <Badge variant="default">
              <Share2 className="mr-1 h-3 w-3" />
              Expires {new Date(latestStmt.share_expires_at).toLocaleString()}
            </Badge>
          </CardContent>
        </Card>
      )}

      {!loading && !summary ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center gap-3 p-12 text-center">
            <p className="text-base font-medium text-slate-800">No trader ledger found yet.</p>
            <p className="max-w-md text-sm text-slate-500">
              Run <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono">make seed</code>{" "}
              to load 30 days of demo transactions, or jump straight into the Judge Live Demo and
              send a message!
            </p>
            <Link href="/demo">
              <Button>Launch Judge Live Demo</Button>
            </Link>
          </CardContent>
        </Card>
      ) : null}

      {summary && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  30-Day Income
                  <ArrowUpRight className="h-4 w-4 text-emerald-600" />
                </CardDescription>
                <CardTitle className="text-2xl text-emerald-700">
                  {formatMoney(summary.total_income_usd, "USD")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                + {formatMoney(summary.total_income_zig, "ZiG")}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  30-Day Stock &amp; Expenses
                  <ArrowDownRight className="h-4 w-4 text-amber-600" />
                </CardDescription>
                <CardTitle className="text-2xl text-slate-900">
                  {formatMoney(summary.total_expenses_usd, "USD")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                + {formatMoney(summary.total_expenses_zig, "ZiG")}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  Net Cashflow
                  <Wallet className="h-4 w-4 text-emerald-700" />
                </CardDescription>
                <CardTitle className="text-2xl text-slate-900">
                  {formatMoney(summary.net_usd, "USD")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Net ZiG: {formatMoney(summary.net_zig, "ZiG")}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  Trading Consistency
                  <CalendarCheck2 className="h-4 w-4 text-sky-600" />
                </CardDescription>
                <CardTitle className="text-2xl text-slate-900">
                  {summary.active_trading_days} / 30 days
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                {summary.transaction_count} structured entries logged
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Daily Cashflow (Last 14 Active Days, USD)</CardTitle>
                <CardDescription>Income vs stock purchases &amp; operating expenses</CardDescription>
              </CardHeader>
              <CardContent>
                <CashflowChart data={summary.daily_series} />
              </CardContent>
            </Card>

            <Card className="border-emerald-200/80 bg-gradient-to-b from-emerald-50/60 to-white">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-emerald-900">
                  <Sparkles className="h-4 w-4 text-emerald-600" />
                  Weekly AI Insights
                </CardTitle>
                <CardDescription>
                  Plain-language summary in trader&apos;s language ({summary.trader.language.toUpperCase()})
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {summary.insights.map((insight, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-emerald-100 bg-white p-3 text-sm text-slate-700 shadow-sm"
                  >
                    {insight}
                  </div>
                ))}
                <p className="pt-1 text-[11px] italic text-slate-400">
                  Self-reported by trader, AI-structured.
                </p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Recent Ledger Entries</CardTitle>
              <CardDescription>
                Every entry links back to its source WhatsApp/WebChat message and can be undone or
                edited.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <LedgerTable transactions={transactions} onDelete={handleDeleteTx} />
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
