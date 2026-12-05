import type { DashboardSummary, Transaction } from "@/lib/api";
import { cn, formatDay, formatMoney, isMoneyIn, parseApiDate, txTypeLabel } from "@/lib/utils";

export const STATEMENT_DAYS = 30;

const LONG_DATE: Intl.DateTimeFormatOptions = { day: "numeric", month: "long", year: "numeric" };

function businessLabel(code: string): string {
  const words = code.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Entries inside the statement window, oldest first, the order the PDF prints them in. */
export function statementRows(transactions: Transaction[], start: Date): Transaction[] {
  return transactions
    .filter((tx) => parseApiDate(tx.occurred_at) >= start)
    .sort((a, b) => parseApiDate(a.occurred_at).getTime() - parseApiDate(b.occurred_at).getTime());
}

/**
 * The monthly statement as a lender will read it, drawn from the same summary
 * and entries the PDF is built from.
 */
export function StatementPreview({
  summary,
  transactions,
  today,
}: {
  summary: DashboardSummary;
  transactions: Transaction[];
  today: Date;
}) {
  /* The same rolling window the API's summary uses: now minus 30 days. */
  const start = new Date(today.getTime() - STATEMENT_DAYS * 24 * 60 * 60 * 1000);
  const rows = statementRows(transactions, start);
  const trader = summary.trader;

  return (
    <article
      aria-labelledby="statement-title"
      className="paper receipt mx-auto w-full max-w-[860px] rounded-[6px] px-5 py-8 sm:px-12 sm:py-12"
    >
      <header className="flex flex-col gap-6 border-b border-line-strong pb-6 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="mono-label">Creditledger</p>
          <h2 id="statement-title" className="display mt-2 text-[28px] text-ink sm:text-[34px]">
            Monthly trading statement
          </h2>
        </div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px] sm:text-right">
          <dt className="text-ink-3">Trader</dt>
          <dd className="text-ink">{trader.name}</dd>
          <dt className="text-ink-3">Business</dt>
          <dd className="text-ink">{businessLabel(trader.business_type)}</dd>
          <dt className="text-ink-3">Period</dt>
          <dd className="figure text-ink">
            {start.toLocaleDateString("en-GB", LONG_DATE)} to{" "}
            {today.toLocaleDateString("en-GB", LONG_DATE)}
          </dd>
        </dl>
      </header>

      <SummaryTable summary={summary} entryCount={rows.length} />
      <TransactionLog rows={rows} />

      <p className="mt-8 border-t border-line pt-4 text-[12px] leading-[18px] text-ink-2">
        Figures are self-reported by the trader over WhatsApp and structured by AI. They are not
        audited. Shared only with the trader&rsquo;s consent.
      </p>
    </article>
  );
}

function SummaryTable({ summary, entryCount }: { summary: DashboardSummary; entryCount: number }) {
  const consistency = Math.round((summary.active_trading_days / STATEMENT_DAYS) * 100);
  const rows = [
    { label: "Money in", usd: summary.total_income_usd, zig: summary.total_income_zig },
    { label: "Money out", usd: -summary.total_expenses_usd, zig: -summary.total_expenses_zig },
    { label: "Net cashflow", usd: summary.net_usd, zig: summary.net_zig, strong: true },
  ];

  return (
    <section aria-labelledby="statement-summary" className="mt-8">
      <h3 id="statement-summary" className="mono-label">
        Cashflow and consistency
      </h3>
      <table className="mt-3 w-full text-[14px]">
        <thead>
          <tr className="border-b border-line-strong text-left text-[12px] text-ink-3">
            <th scope="col" className="py-2 font-normal">
              <span className="sr-only">Figure</span>
            </th>
            <th scope="col" className="py-2 text-right font-normal">
              US dollars
            </th>
            <th scope="col" className="py-2 text-right font-normal">
              ZiG
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className={cn("border-b border-line", row.strong && "font-medium")}>
              <th
                scope="row"
                className={cn(
                  "py-2.5 text-left text-ink",
                  row.strong ? "font-medium" : "font-normal",
                )}
              >
                {row.label}
              </th>
              <td className="figure py-2.5 text-right">{formatMoney(row.usd, "USD")}</td>
              <td className="figure py-2.5 text-right">{formatMoney(row.zig, "ZiG")}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
        <Stat
          label="Days with entries"
          value={`${summary.active_trading_days} of ${STATEMENT_DAYS}`}
        />
        <Stat label="Consistency" value={`${consistency}%`} />
        <Stat label="Entries" value={String(entryCount)} />
      </div>
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[8px] bg-wash px-4 py-3">
      <p className="text-[12px] text-ink-3">{label}</p>
      <p className="figure-lead mt-1 text-[24px] leading-7 text-ink">{value}</p>
    </div>
  );
}

function TransactionLog({ rows }: { rows: Transaction[] }) {
  return (
    <section aria-labelledby="statement-log" className="mt-10">
      <h3 id="statement-log" className="mono-label">
        Transaction log
      </h3>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[520px] text-[13px]">
          <thead>
            <tr className="border-b border-line-strong text-left text-[12px] text-ink-3">
              <th scope="col" className="py-2 pr-3 font-normal">
                Date
              </th>
              <th scope="col" className="py-2 pr-3 font-normal">
                Type
              </th>
              <th scope="col" className="py-2 pr-3 font-normal">
                Item
              </th>
              <th scope="col" className="py-2 pr-3 font-normal">
                Counterparty
              </th>
              <th scope="col" className="py-2 text-right font-normal">
                Amount
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={5} className="py-6 text-center text-ink-2">
                  No entries in this period
                </td>
              </tr>
            )}
            {rows.map((tx) => {
              const signed = isMoneyIn(tx.tx_type) ? Number(tx.amount) : -Number(tx.amount);
              return (
                <tr key={tx.id} className="border-b border-line">
                  <td className="figure whitespace-nowrap py-2 pr-3 text-ink-2">
                    {formatDay(parseApiDate(tx.occurred_at))}
                  </td>
                  <td className="py-2 pr-3">{txTypeLabel(tx.tx_type)}</td>
                  <td className="py-2 pr-3">
                    {tx.quantity ? `${tx.quantity} × ` : ""}
                    {tx.item}
                  </td>
                  <td className="py-2 pr-3 text-ink-2">{tx.counterparty ?? "–"}</td>
                  <td
                    className={cn(
                      "figure whitespace-nowrap py-2 text-right",
                      signed < 0 && "text-neg",
                    )}
                  >
                    {formatMoney(signed, tx.currency)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
