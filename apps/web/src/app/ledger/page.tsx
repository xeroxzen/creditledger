"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Download, FileText, Sheet } from "lucide-react";
import {
  api,
  API_URL,
  ApiError,
  saveFile,
  type DashboardSummary,
  type MonthSummary,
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
  formatMoney,
  parseApiDate,
} from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { CashflowChart } from "@/components/cashflow-chart";
import { LedgerTable } from "@/components/ledger-table";
import { MoneySummary } from "@/components/money-summary";
import { LedgerSpot, PixelLoader } from "@/components/ui/marks";

type LoadState = "loading" | "ready" | "empty" | "error";

export default function DashboardPage() {
  const [state, setState] = useState<LoadState>("loading");
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [traders, setTraders] = useState<Trader[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);

  const [statement, setStatement] = useState<Statement | null>(null);
  const [statementBusy, setStatementBusy] = useState(false);
  const [statementError, setStatementError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [chartCurrency, setChartCurrency] = useState<"USD" | "ZiG">("USD");
  const [months, setMonths] = useState<MonthSummary[]>([]);
  const [monthBusy, setMonthBusy] = useState<string | null>(null);

  const loadTrader = useCallback(async (traderId: string) => {
    const [sum, txs, monthList] = await Promise.all([
      api.getSummary(traderId),
      api.listTransactions(traderId),
      // An older API has no months endpoint; the page works without it.
      api.listMonths(traderId).catch(() => [] as MonthSummary[]),
    ]);
    setSummary(sum);
    setTransactions(txs);
    setMonths(monthList);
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

  const downloadMonthStatement = async (month: string) => {
    if (!selectedId) return;
    setMonthBusy(month);
    setStatementError(null);
    setCopied(false);
    try {
      const created = await api.createStatement(selectedId, month);
      setStatement(created);
      saveFile(api.statementPdfUrl(created.id));
    } catch (err) {
      setStatementError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setMonthBusy(null);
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
      <header className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="display text-[34px] text-ink sm:text-[40px]">{trader.name}</h1>
        <div className="flex items-center gap-2">
          {traders.length > 1 && (
            <Select
              aria-label="Trader"
              className="w-44"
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
          <Button variant="outline" onClick={() => saveFile(api.ledgerCsvUrl(selectedId))}>
            Export
          </Button>
          <Button
            onClick={() => void downloadStatement()}
            disabled={statementBusy}
            aria-busy={statementBusy}
          >
            {statementBusy ? <PixelLoader /> : <Download className="h-4 w-4" strokeWidth={2} />}
            Statement
          </Button>
        </div>
      </header>

      <div aria-live="polite">
        {statementError && <p className="mt-4 text-out">The statement was not created. {statementError}</p>}
        {statement && (
          <p className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-ink-2">
            Downloaded.
            <a
              className="link"
              href={api.sharedPdfUrl(statement.share_token)}
              target="_blank"
              rel="noreferrer"
            >
              Lender link
            </a>
            <button type="button" className="link" onClick={() => void copyShareLink()}>
              {copied ? "Copied" : "Copy"}
            </button>
            <span className="text-ink-3">
              Expires {formatDay(parseApiDate(statement.share_expires_at))}
            </span>
          </p>
        )}
      </div>

      <section
        aria-label="Net position, last 30 days"
        className="hero mt-6 rounded-[28px] px-7 py-8 sm:px-10 sm:py-10"
      >
        <div className="grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
          <MoneySummary summary={summary} />
          <TradingDays transactions={transactions} />
        </div>
      </section>

      <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <section aria-labelledby="cashflow-title" className="panel min-w-0 px-6 py-6">
          <div className="flex items-center justify-between gap-4">
            <h2 id="cashflow-title" className="text-[20px] font-semibold tracking-[-0.02em] text-ink">
              Cashflow
            </h2>
            <div className="flex rounded-[9px] bg-wash p-0.5" role="group" aria-label="Currency">
              {(["USD", "ZiG"] as const).map((code) => (
                <button
                  key={code}
                  type="button"
                  aria-pressed={chartCurrency === code}
                  onClick={() => setChartCurrency(code)}
                  className={cn(
                    "h-7 min-w-[56px] rounded-[7px] px-3 text-[13px] font-medium transition-[background-color,box-shadow] duration-200",
                    chartCurrency === code
                      ? "bg-white text-ink shadow-[0_3px_8px_rgba(0,0,0,0.12),0_3px_1px_rgba(0,0,0,0.04)]"
                      : "text-ink",
                  )}
                >
                  {code}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-6">
            <CashflowChart
              key={chartCurrency}
              points={chartCurrency === "USD" ? usdSeries : zigSeries}
              currency={chartCurrency}
              title={chartCurrency === "USD" ? "US dollars" : "ZiG"}
            />
          </div>
        </section>

        <section aria-labelledby="insights-title" className="panel min-w-0 px-6 py-6">
          <h2 id="insights-title" className="text-[20px] font-semibold tracking-[-0.02em] text-ink">
            This week
          </h2>
          {summary.insights.length ? (
            <ul className="mt-4 divide-y divide-line">
              {summary.insights.slice(0, 3).map((insight, index) => (
                <li
                  key={index}
                  className="py-3 text-[15px] leading-[21px] text-ink first:pt-0 last:pb-0"
                  lang={trader.language}
                >
                  {insight}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-6 text-ink-3">Nothing yet</p>
          )}
        </section>
      </div>

      {months.length > 0 && (
        <section aria-labelledby="months-title" className="panel mt-4 overflow-hidden">
          <div className="flex items-center justify-between gap-4 px-6 pb-2 pt-5">
            <h2 id="months-title" className="text-[20px] font-semibold tracking-[-0.02em] text-ink">
              Months
            </h2>
            <button
              type="button"
              className="link text-[15px]"
              onClick={() => saveFile(api.monthsCsvUrl(selectedId))}
            >
              Download all
            </button>
          </div>
          <ul>
            {months.map((m) => (
              <li
                key={m.month}
                className="flex min-h-[56px] items-center gap-4 border-t border-line px-6 py-2"
              >
                <span className="min-w-0 flex-1 truncate text-ink">{m.label}</span>
                <span className="figure hidden w-28 text-right text-ink sm:block">
                  {formatMoney(m.totals.USD.net, "USD")}
                </span>
                <span className="figure hidden w-32 text-right text-ink-2 sm:block">
                  {formatMoney(m.totals.ZiG.net, "ZiG")}
                </span>
                <span className="flex shrink-0 gap-1 text-accent">
                  <button
                    type="button"
                    aria-label={`Download the ${m.label} statement as a PDF`}
                    title="Statement (PDF)"
                    disabled={monthBusy !== null}
                    onClick={() => void downloadMonthStatement(m.month)}
                    className="flex h-11 w-11 items-center justify-center rounded-full transition-[background-color,transform] duration-200 hover:bg-wash active:scale-[0.92] disabled:opacity-40 sm:h-9 sm:w-9"
                  >
                    {monthBusy === m.month ? (
                      <PixelLoader />
                    ) : (
                      <FileText className="h-[18px] w-[18px]" strokeWidth={1.75} />
                    )}
                  </button>
                  <button
                    type="button"
                    aria-label={`Download the ${m.label} ledger as a spreadsheet`}
                    title="Ledger (CSV)"
                    onClick={() => saveFile(api.ledgerCsvUrl(selectedId, m.month))}
                    className="flex h-11 w-11 items-center justify-center rounded-full transition-[background-color,transform] duration-200 hover:bg-wash active:scale-[0.92] sm:h-9 sm:w-9"
                  >
                    <Sheet className="h-[18px] w-[18px]" strokeWidth={1.75} />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-label="Ledger" className="mt-4">
        <LedgerTable
          heading="Ledger"
          transactions={transactions}
          onUpdate={updateTx}
          onDelete={deleteTx}
          showConfidence
        />
      </section>
    </div>
  );
}

/**
 * One square per calendar day, filled when the trader recorded anything that
 * day. A lender reads this as how regularly the business trades.
 */
function TradingDays({ transactions }: { transactions: Transaction[] }) {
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
      <p className="mono-label">Trading days</p>
      <p className="mt-1 text-[40px] leading-[1.05] text-ink sm:text-[52px] lg:text-[60px]">
        <span className="figure-lead">{activeCount}</span>
        <span className="ml-2 text-[15px] tracking-normal text-ink-2">of 30</span>
      </p>
      <div
        className="mt-4 grid max-w-[300px] grid-cols-[repeat(30,minmax(0,1fr))] gap-[3px]"
        role="img"
        aria-label={`Entries were recorded on ${activeCount} of the last 30 days`}
      >
        {days.map((d) => (
          <span
            key={d.date.toISOString()}
            title={`${formatDay(d.date)}: ${d.active ? "entries recorded" : "no entries"}`}
            className={cn("h-3 rounded-full", d.active ? "bg-ink" : "bg-line-strong")}
          />
        ))}
      </div>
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
