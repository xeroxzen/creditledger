"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Check, Copy, Download, RefreshCw } from "lucide-react";
import {
  api,
  API_URL,
  ApiError,
  saveFile,
  type DashboardSummary,
  type Statement,
  type Trader,
  type Transaction,
  type TransactionUpdate,
} from "@/lib/api";
import {
  cn,
  dailySeries,
  dayKey,
  formatDay,
  formatTime,
  languageName,
  parseApiDate,
} from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { CashflowChart } from "@/components/cashflow-chart";
import { LedgerTable } from "@/components/ledger-table";
import { MoneySummary } from "@/components/money-summary";
import { LedgerSpot, PixelLoader } from "@/components/ui/marks";

type LoadState = "loading" | "ready" | "empty" | "error";

const BUSINESS_TYPES: Record<string, string> = {
  market_vendor: "Market vendor",
  tuckshop: "Tuckshop",
  hairdresser: "Hairdresser",
};

function businessLabel(code: string): string {
  if (BUSINESS_TYPES[code]) return BUSINESS_TYPES[code];
  const words = code.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export default function DashboardPage() {
  const [state, setState] = useState<LoadState>("loading");
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [traders, setTraders] = useState<Trader[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const [statement, setStatement] = useState<Statement | null>(null);
  const [statementBusy, setStatementBusy] = useState(false);
  const [statementError, setStatementError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const loadTrader = useCallback(async (traderId: string) => {
    const [sum, txs] = await Promise.all([api.getSummary(traderId), api.listTransactions(traderId)]);
    setSummary(sum);
    setTransactions(txs);
  }, []);

  const load = useCallback(
    async (preferredId?: string) => {
      try {
        const list = await api.listTraders();
        setTraders(list);
        const target = list.find((t) => t.id === preferredId) ?? list[0];
        if (!target) {
          setSummary(null);
          setTransactions([]);
          setState("empty");
          return;
        }
        setSelectedId(target.id);
        await loadTrader(target.id);
        setLoadError(null);
        setState("ready");
      } catch (err) {
        setLoadError(err instanceof ApiError ? err : new ApiError("Something went wrong"));
        setState("error");
      }
    },
    [loadTrader],
  );

  useEffect(() => {
    void load();
  }, [load]);

  const retry = () => {
    setState("loading");
    void load(selectedId);
  };

  const refresh = async () => {
    setRefreshing(true);
    await load(selectedId);
    setRefreshing(false);
  };

  const selectTrader = (traderId: string) => {
    setStatement(null);
    setStatementError(null);
    setState("loading");
    void load(traderId);
  };

  const downloadStatement = async () => {
    if (!selectedId) return;
    setStatementBusy(true);
    setStatementError(null);
    setCopied(false);
    try {
      const created = await api.createStatement(selectedId);
      setStatement(created);
      saveFile(api.statementPdfUrl(created.id));
    } catch (err) {
      setStatementError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setStatementBusy(false);
    }
  };

  const copyShareLink = async () => {
    if (!statement) return;
    try {
      await navigator.clipboard.writeText(api.sharedPdfUrl(statement.share_token));
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  const updateTx = async (id: string, changes: TransactionUpdate) => {
    await api.updateTransaction(id, changes);
    await loadTrader(selectedId);
  };

  const deleteTx = async (id: string) => {
    await api.deleteTransaction(id);
    await loadTrader(selectedId);
  };

  const usdSeries = useMemo(() => dailySeries(transactions, "USD", 14), [transactions]);
  const zigSeries = useMemo(() => dailySeries(transactions, "ZiG", 14), [transactions]);

  if (state === "loading") return <DashboardSkeleton />;

  if (state === "error") {
    return (
      <StatePanel
        quiet
        title="The ledger could not be loaded"
        body={
          loadError?.unreachable ? (
            <>
              The API at <span className="figure text-ink">{API_URL}</span> did not answer. Start it
              with <span className="figure text-ink">make dev</span> and try again. Nothing here
              needs the internet.
            </>
          ) : (
            <>{loadError?.message}</>
          )
        }
        action={<Button onClick={retry}>Try again</Button>}
      />
    );
  }

  if (state === "empty" || !summary) {
    return (
      <StatePanel
        title="No ledger yet"
        body={
          <>
            A ledger starts with the first message a trader sends. Send one in the live demo, or
            load 30 days of sample entries with <span className="figure text-ink">make seed</span>.
          </>
        }
        action={
          <Link
            href="/demo"
            className="inline-flex h-11 items-center rounded-control bg-accent px-4 text-sm font-medium text-onaccent transition-colors duration-150 hover:bg-accent-strong sm:h-9"
          >
            Open the live demo
          </Link>
        }
      />
    );
  }

  const trader = summary.trader;

  return (
    <div className="enter">
      <header className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <p className="kicker">
            {businessLabel(trader.business_type)}, messages in {languageName(trader.language)}
          </p>
          <h1 className="display mt-4 text-[40px] text-ink sm:text-[56px] lg:text-[68px]">
            <span className="reveal">
              <span>{trader.name}</span>
            </span>
          </h1>
          <p className="mt-4 max-w-[58ch] text-[15px] leading-6 text-ink-2">
            This ledger was built from the WhatsApp messages and voice notes the trader sent. The
            figures are self-reported by the trader and structured by AI.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {traders.length > 1 && (
            <Select
              aria-label="Trader"
              className="w-full sm:w-56"
              value={selectedId}
              onChange={(e) => selectTrader(e.target.value)}
            >
              {traders.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          )}
          <Button
            variant="outline"
            size="icon"
            aria-label="Refresh the ledger"
            title="Refresh"
            onClick={() => void refresh()}
            disabled={refreshing}
          >
            <RefreshCw
              className={cn("h-4 w-4", refreshing && "animate-spin motion-reduce:animate-none")}
              strokeWidth={1.5}
            />
          </Button>
          <Button
            className="flex-1 sm:flex-none"
            onClick={() => void downloadStatement()}
            disabled={statementBusy}
            aria-busy={statementBusy}
          >
            {statementBusy ? <PixelLoader /> : <Download className="h-4 w-4" strokeWidth={2} />}
            Download statement (PDF)
          </Button>
        </div>
      </header>

      <div aria-live="polite">
        {statementError && (
          <p className="panel mt-6 px-4 py-3 text-out">
            The statement was not created. {statementError}
          </p>
        )}
        {statement && (
          <div className="panel mt-6 flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="min-w-0 text-ink-2">
              <span className="text-ink">The statement has been downloaded.</span> A lender can open
              the same PDF with a private link until{" "}
              <span className="figure text-ink">
                {formatDay(parseApiDate(statement.share_expires_at))},{" "}
                {formatTime(parseApiDate(statement.share_expires_at))}
              </span>
              .
            </p>
            <div className="flex shrink-0 items-center gap-2">
              <a
                className="link px-1"
                href={api.sharedPdfUrl(statement.share_token)}
                target="_blank"
                rel="noreferrer"
              >
                Open lender link
              </a>
              <Button variant="outline" size="sm" onClick={() => void copyShareLink()}>
                {copied ? (
                  <Check className="h-4 w-4" strokeWidth={1.5} />
                ) : (
                  <Copy className="h-4 w-4" strokeWidth={1.5} />
                )}
                {copied ? "Link copied" : "Copy lender link"}
              </Button>
            </div>
          </div>
        )}
      </div>

      <section
        aria-labelledby="summary-title"
        className="hero relative mt-8 overflow-hidden rounded-[20px] px-5 py-6 sm:px-8 sm:py-8"
      >
        <div aria-hidden="true" className="dots pointer-events-none absolute inset-0" />
        <div className="relative">
          <h2 id="summary-title" className="mono-label">
            Last 30 days
          </h2>
          <div className="mt-5 grid gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
            <MoneySummary summary={summary} />
            <TradingDays transactions={transactions} entryCount={summary.transaction_count} />
          </div>
        </div>
      </section>

      <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <section aria-labelledby="cashflow-title" className="panel min-w-0 px-5 py-6 sm:px-8">
          <h2 id="cashflow-title" className="mono-label">
            Cashflow, last 14 days
          </h2>
          <div className="mt-5 grid gap-10">
            <CashflowChart points={usdSeries} currency="USD" title="US dollars" />
            <CashflowChart points={zigSeries} currency="ZiG" title="ZiG" />
          </div>
        </section>

        <section aria-labelledby="insights-title" className="panel min-w-0 px-5 py-6 sm:px-8">
          <h2 id="insights-title" className="mono-label">
            This week&rsquo;s insights
          </h2>
          <p className="mt-1 text-[13px] text-ink-2">
            Written by AI for the trader, in {languageName(trader.language)}
          </p>
          {summary.insights.length ? (
            <ol className="mt-5 grid gap-6">
              {summary.insights.slice(0, 3).map((insight, index) => (
                <li key={index} className="grid grid-cols-[auto_1fr] gap-x-4">
                  <span className="figure-lead text-[32px] leading-8 text-accent">{index + 1}</span>
                  <p
                    className="min-w-0 text-[16px] leading-[24px] tracking-[-0.015em] text-ink"
                    lang={trader.language}
                  >
                    {insight}
                  </p>
                </li>
              ))}
            </ol>
          ) : (
            <p className="mt-5 text-[13px] text-ink-2">
              Insights appear after the first week of entries
            </p>
          )}
        </section>
      </div>

      <section aria-labelledby="ledger-title" className="mt-14">
        <div className="mx-auto max-w-[920px]">
          <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
            <h2 id="ledger-title" className="display text-[32px] text-ink sm:text-[40px]">
              The ledger
            </h2>
            <p className="max-w-[40ch] text-[13px] text-ink-2 sm:text-right">
              Fix an entry the AI got wrong, or delete it. Edited entries are marked.
            </p>
          </div>
          <LedgerTable
            className="mt-6"
            heading={trader.name}
            transactions={transactions}
            onUpdate={updateTx}
            onDelete={deleteTx}
            showConfidence
          />
        </div>
      </section>
    </div>
  );
}

/**
 * One square per calendar day, filled when the trader recorded anything that
 * day. A lender reads this as how regularly the business trades.
 */
function TradingDays({
  transactions,
  entryCount,
}: {
  transactions: Transaction[];
  entryCount: number;
}) {
  const days = useMemo(() => {
    const active = new Set(transactions.map((tx) => dayKey(parseApiDate(tx.occurred_at))));
    const today = new Date();
    return Array.from({ length: 30 }, (_, i) => {
      const date = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (29 - i));
      return { date, active: active.has(dayKey(date)) };
    });
  }, [transactions]);
  const activeCount = days.filter((d) => d.active).length;

  return (
    <div className="min-w-0">
      <p className="mono-label">Days with entries</p>
      <p className="mt-2 text-[40px] leading-[0.95] text-ink sm:text-[56px] xl:text-[68px]">
        <span className="figure-lead">{activeCount}</span>
        <span className="ml-2 font-sans text-sm font-normal tracking-normal text-ink-2">of the last 30</span>
      </p>
      <div
        className="mt-5 grid max-w-[360px] grid-cols-[repeat(30,minmax(0,1fr))] gap-[3px]"
        role="img"
        aria-label={`Entries were recorded on ${activeCount} of the last 30 days`}
      >
        {days.map((d) => (
          <span
            key={d.date.toISOString()}
            title={`${formatDay(d.date)}: ${d.active ? "entries recorded" : "no entries"}`}
            className={cn(
              "h-5 rounded-[1px]",
              d.active ? "bg-ink" : "bg-transparent shadow-[inset_0_0_0_1px_var(--line-strong)]",
            )}
          />
        ))}
      </div>
      <p className="mt-1 flex max-w-[360px] justify-between text-[11px] leading-4 text-ink-3">
        <span>{formatDay(days[0].date)}</span>
        <span>Today</span>
      </p>
      <p className="mt-2 text-[13px] leading-5 text-ink-2">
        <span className="figure text-ink">{entryCount}</span> entries in the period. An empty square
        is a day with none.
      </p>
    </div>
  );
}

function StatePanel({
  title,
  body,
  action,
  quiet = false,
}: {
  quiet?: boolean;
  title: string;
  body: React.ReactNode;
  action: React.ReactNode;
}) {
  return (
    <div className="mx-auto max-w-md py-16 sm:py-24">
      <LedgerSpot quiet={quiet} className="mb-5" />
      <h1 className="display text-[32px] text-ink">{title}</h1>
      <p className="mt-2 text-ink-2">{body}</p>
      <div className="mt-5">{action}</div>
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div role="status" aria-label="Loading the ledger">
      <div className="skeleton h-4 w-48" />
      <div className="skeleton mt-2 h-9 w-72 max-w-full" />
      <div className="skeleton mt-3 h-4 w-full max-w-[520px]" />
      <div className="mt-10 grid gap-x-12 gap-y-6 border-t border-line pt-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="grid grid-cols-2 gap-x-12">
          <div className="skeleton h-24" />
          <div className="skeleton h-24" />
        </div>
        <div className="skeleton h-24" />
      </div>
      <div className="mt-10 grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="skeleton h-64" />
        <div className="skeleton h-64" />
      </div>
      <div className="mt-10 space-y-2">
        {Array.from({ length: 6 }, (_, i) => (
          <div key={i} className="skeleton h-9" />
        ))}
      </div>
    </div>
  );
}
