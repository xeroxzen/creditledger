"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { api, API_URL, saveFile, type Statement, type Trader, type Transaction } from "@/lib/api";
import { buildStatement, STATEMENT_DAYS, type StatementFigures } from "@/lib/statement";
import { CURRENCIES, cn, formatMoney, parseApiDate, txTypeLabel, type Currency } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { LedgerSpot, PixelLoader } from "@/components/ui/marks";

type LoadState = "loading" | "ready" | "empty" | "error";

const CURRENCY_NAMES: Record<Currency, string> = { USD: "US dollars", ZiG: "ZiG" };

function formatLongDate(date: Date): string {
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export default function StatementPage() {
  const [state, setState] = useState<LoadState>("loading");
  const [trader, setTrader] = useState<Trader | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [generatedAt, setGeneratedAt] = useState(() => new Date());

  const load = useCallback(async () => {
    try {
      const traders = await api.listTraders();
      const first = traders[0];
      if (!first) {
        setState("empty");
        return;
      }
      setTrader(first);
      setTransactions(await api.listTransactions(first.id));
      setGeneratedAt(new Date());
      setState("ready");
    } catch {
      setState("error");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const figures = useMemo(
    () => buildStatement(transactions, generatedAt),
    [transactions, generatedAt],
  );

  return (
    <div className="enter">
      <header className="flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
        <div>
          <p className="kicker">For lenders</p>
          <h1 className="display mt-4 text-[40px] text-ink sm:text-[56px]">Monthly statement</h1>
          <p className="mt-3 max-w-[60ch] text-[15px] leading-6 text-ink-2">
            What a lender sees when the trader shares a statement: the last {STATEMENT_DAYS} days
            of the ledger, by currency, and how many of those days she traded.
          </p>
        </div>
        {state === "ready" && trader && <StatementActions traderId={trader.id} />}
      </header>

      <div className="mt-10">
        {state === "loading" && (
          <div role="status" aria-label="Loading the statement" className="space-y-3">
            <div className="skeleton h-24" />
            <div className="skeleton h-40" />
            <div className="skeleton h-64" />
          </div>
        )}
        {state === "error" && <LoadError onRetry={() => { setState("loading"); void load(); }} />}
        {state === "empty" && (
          <div className="flex flex-col items-start gap-4">
            <LedgerSpot quiet />
            <p className="text-ink-2">
              No trader yet. Run <span className="figure text-ink">make seed</span>, or send a
              message from the live demo.
            </p>
          </div>
        )}
        {state === "ready" && trader && (
          <StatementDocument trader={trader} figures={figures} generatedAt={generatedAt} />
        )}
      </div>
    </div>
  );
}

function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="border-t border-line-strong pt-4">
      <p className="text-ink">The statement could not be loaded</p>
      <p className="mt-1 max-w-md text-ink-2">
        The API at <span className="figure text-ink">{API_URL}</span> did not answer. Start it
        with <span className="figure text-ink">make dev</span> and try again.
      </p>
      <Button className="mt-4" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

function StatementActions({ traderId }: { traderId: string }) {
  const [statement, setStatement] = useState<Statement | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const download = async () => {
    setBusy(true);
    setError(null);
    try {
      const created = await api.createStatement(traderId);
      setStatement(created);
      saveFile(api.statementPdfUrl(created.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  const copyLink = async () => {
    if (!statement) return;
    try {
      await navigator.clipboard.writeText(api.sharedPdfUrl(statement.share_token));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("The browser did not allow copying. Download the PDF instead.");
    }
  };

  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <div className="flex flex-wrap gap-2">
        {statement && (
          <Button variant="outline" onClick={() => void copyLink()}>
            {copied ? <Check className="h-4 w-4" strokeWidth={1.5} /> : <Copy className="h-4 w-4" strokeWidth={1.5} />}
            {copied ? "Link copied" : "Copy lender link"}
          </Button>
        )}
        <Button onClick={() => void download()} disabled={busy} aria-busy={busy}>
          {busy ? <PixelLoader /> : <Download className="h-4 w-4" strokeWidth={1.5} />}
          Download PDF
        </Button>
      </div>
      {statement && !error && (
        <p className="text-[13px] text-ink-2">
          Lender link expires {formatLongDate(parseApiDate(statement.share_expires_at))}
        </p>
      )}
      {error && (
        <p role="alert" className="text-[13px] text-out">
          {error}
        </p>
      )}
    </div>
  );
}

function StatementDocument({
  trader,
  figures,
  generatedAt,
}: {
  trader: Trader;
  figures: StatementFigures;
  generatedAt: Date;
}) {
  return (
    <article aria-label="Monthly trading statement" className="receipt mx-auto max-w-[980px]">
      <div className="paper sheet px-6 pb-12 pt-8 sm:px-10">
        <header className="flex flex-wrap items-start justify-between gap-x-8 gap-y-3 border-b border-line-strong pb-5">
          <div>
            <p className="mono-label">Creditledger monthly trading statement</p>
            <h2 className="display mt-2 text-[28px] text-ink sm:text-[32px]">{trader.name}</h2>
          </div>
          <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-1 text-[13px]">
            <dt className="text-ink-3">Period</dt>
            <dd className="figure text-ink">
              {formatLongDate(figures.periodStart)} to {formatLongDate(figures.periodEnd)}
            </dd>
            <dt className="text-ink-3">Generated</dt>
            <dd className="figure text-ink">{formatLongDate(generatedAt)}</dd>
          </dl>
        </header>

        <SummaryTable figures={figures} />
        <ConsistencyStrip figures={figures} />
        <EntryLog entries={figures.entries} />

        <p className="mt-8 border-t border-line pt-4 text-[13px] italic text-ink-2">
          Self-reported by trader, AI-structured. Shared only by explicit trader consent.
          Creditledger does not score credit or make lending decisions.
        </p>
      </div>
    </article>
  );
}

function SummaryTable({ figures }: { figures: StatementFigures }) {
  const rows: { label: string; key: "moneyIn" | "moneyOut" | "net"; strong?: boolean }[] = [
    { label: "Money in (sales, loans received)", key: "moneyIn" },
    { label: "Money out (stock, expenses, credit given)", key: "moneyOut" },
    { label: "Net cash flow", key: "net", strong: true },
  ];
  return (
    <section aria-labelledby="summary-title" className="mt-7">
      <h3 id="summary-title" className="mono-label">Cash flow</h3>
      <table className="mt-3 w-full text-[14px]">
        <thead>
          <tr className="border-b border-line-strong text-left">
            <th scope="col" className="py-2 font-normal text-ink-3">
              <span className="sr-only">Measure</span>
            </th>
            {CURRENCIES.map((c) => (
              <th key={c} scope="col" className="py-2 text-right font-normal text-ink-3">
                {CURRENCY_NAMES[c]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className={cn("border-b border-line", row.strong && "border-line-strong")}>
              <th scope="row" className={cn("py-2.5 pr-4 text-left font-normal", row.strong ? "text-ink" : "text-ink-2")}>
                {row.label}
              </th>
              {CURRENCIES.map((c) => (
                <td key={c} className={cn("figure py-2.5 text-right", row.strong ? "text-[16px] text-ink" : "text-ink")}>
                  {formatMoney(row.key === "moneyOut" ? -figures.totals[c][row.key] : figures.totals[c][row.key], c)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function ConsistencyStrip({ figures }: { figures: StatementFigures }) {
  return (
    <section aria-labelledby="consistency-title" className="mt-8">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 id="consistency-title" className="mono-label">Trading days</h3>
        <p className="text-[13px] text-ink-2">
          <span className="figure text-ink">
            {figures.activeDays} of {figures.days.length}
          </span>{" "}
          days with entries ({figures.consistencyPct}%), {figures.entries.length} entries
        </p>
      </div>
      <ol className="mt-3 grid grid-cols-[repeat(15,minmax(0,1fr))] gap-1.5 sm:grid-cols-[repeat(30,minmax(0,1fr))]">
        {figures.days.map((day) => (
          <li
            key={day.key}
            title={`${formatLongDate(day.date)}: ${day.active ? "traded" : "no entries"}`}
            className={cn("aspect-square rounded-[3px]", day.active ? "bg-ink" : "bg-wash shadow-[inset_0_0_0_1px_var(--line)]")}
          >
            <span className="sr-only">
              {formatLongDate(day.date)}, {day.active ? "traded" : "no entries"}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function EntryLog({ entries }: { entries: Transaction[] }) {
  return (
    <section aria-labelledby="log-title" className="mt-8">
      <h3 id="log-title" className="mono-label">Entries</h3>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[560px] text-[13px]">
          <thead>
            <tr className="border-b border-line-strong text-left text-ink-3">
              <th scope="col" className="py-2 font-normal">Date</th>
              <th scope="col" className="py-2 font-normal">Type</th>
              <th scope="col" className="py-2 font-normal">Item</th>
              <th scope="col" className="py-2 font-normal">From / to</th>
              <th scope="col" className="py-2 text-right font-normal">Amount</th>
            </tr>
          </thead>
          <tbody>
            {entries.length === 0 && (
              <tr>
                <td colSpan={5} className="py-6 text-ink-2">No entries in this period</td>
              </tr>
            )}
            {entries.map((tx) => (
              <tr key={tx.id} className="border-b border-line">
                <td className="figure py-2 text-ink-2">{formatLongDate(parseApiDate(tx.occurred_at))}</td>
                <td className="py-2 text-ink-2">{txTypeLabel(tx.tx_type)}</td>
                <td className="py-2 text-ink">
                  {tx.item}
                  {tx.quantity !== null && <span className="figure text-ink-3"> x{tx.quantity}</span>}
                </td>
                <td className="py-2 text-ink-2">{tx.counterparty ?? ""}</td>
                <td className="figure py-2 text-right text-ink">{formatMoney(tx.amount, tx.currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
