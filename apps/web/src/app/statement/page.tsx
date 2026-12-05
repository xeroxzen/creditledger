"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Check, Copy, Download } from "lucide-react";
import {
  api,
  API_URL,
  ApiError,
  saveFile,
  type DashboardSummary,
  type Statement,
  type Trader,
  type Transaction,
} from "@/lib/api";
import { formatDay, formatTime, parseApiDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { LedgerSpot, PixelLoader } from "@/components/ui/marks";
import { StatementPreview } from "@/components/statement-preview";

type LoadState = "loading" | "ready" | "empty" | "error";

interface Loaded {
  summary: DashboardSummary;
  transactions: Transaction[];
  today: Date;
}

export default function StatementPage() {
  const [state, setState] = useState<LoadState>("loading");
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [traders, setTraders] = useState<Trader[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [loaded, setLoaded] = useState<Loaded | null>(null);

  const load = useCallback(async (preferredId?: string) => {
    try {
      const list = await api.listTraders();
      setTraders(list);
      const target = list.find((t) => t.id === preferredId) ?? list[0];
      if (!target) {
        setState("empty");
        return;
      }
      setSelectedId(target.id);
      const [summary, transactions] = await Promise.all([
        api.getSummary(target.id),
        api.listTransactions(target.id),
      ]);
      setLoaded({ summary, transactions, today: new Date() });
      setLoadError(null);
      setState("ready");
    } catch (err) {
      setLoadError(err instanceof ApiError ? err : new ApiError("Something went wrong"));
      setState("error");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const reload = (traderId?: string) => {
    setState("loading");
    void load(traderId ?? selectedId);
  };

  if (state === "loading") return <StatementSkeleton />;
  if (state === "error") return <ErrorPanel error={loadError} onRetry={() => reload()} />;
  if (state === "empty" || !loaded) return <EmptyPanel />;

  return (
    <div className="enter">
      <header className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="kicker">Statement preview</p>
          <h1 className="display mt-4 text-[40px] text-ink sm:text-[56px]">
            <span className="reveal">
              <span>What a lender sees</span>
            </span>
          </h1>
          <p className="mt-4 max-w-[58ch] text-[15px] leading-6 text-ink-2">
            The last 30 days of the ledger for {loaded.summary.trader.name}, laid out the way the
            PDF prints it. The trader decides who receives it.
          </p>
        </div>
        {traders.length > 1 && (
          <Select
            aria-label="Trader"
            className="w-full sm:w-56"
            value={selectedId}
            onChange={(e) => reload(e.target.value)}
          >
            {traders.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        )}
      </header>

      <StatementActions traderId={selectedId} />

      <div className="mt-8">
        <StatementPreview
          summary={loaded.summary}
          transactions={loaded.transactions}
          today={loaded.today}
        />
      </div>
    </div>
  );
}

/** Creates the statement on the API, saves its PDF, and offers the lender link. */
function StatementActions({ traderId }: { traderId: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statement, setStatement] = useState<Statement | null>(null);
  const [copied, setCopied] = useState(false);

  const download = async () => {
    setBusy(true);
    setError(null);
    setCopied(false);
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

  const copy = async () => {
    if (!statement) return;
    try {
      await navigator.clipboard.writeText(api.sharedPdfUrl(statement.share_token));
      setCopied(true);
    } catch {
      // Clipboard access can be refused; the link is still on screen to copy by hand.
      setCopied(false);
    }
  };

  return (
    <div className="panel mt-8 flex flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
      <div className="min-w-0" aria-live="polite">
        {error ? (
          <p className="text-out">The statement was not created. {error}</p>
        ) : statement ? (
          <p className="text-ink-2">
            <span className="text-ink">Downloaded.</span> The lender link works until{" "}
            <span className="figure text-ink">
              {formatDay(parseApiDate(statement.share_expires_at))},{" "}
              {formatTime(parseApiDate(statement.share_expires_at))}
            </span>
            .
          </p>
        ) : (
          <p className="text-ink-2">
            The PDF is generated fresh from the ledger when you download it.
          </p>
        )}
      </div>
      <div className="flex shrink-0 flex-wrap gap-2">
        {statement && (
          <Button variant="outline" onClick={() => void copy()}>
            {copied ? (
              <Check className="h-4 w-4" strokeWidth={1.5} />
            ) : (
              <Copy className="h-4 w-4" strokeWidth={1.5} />
            )}
            {copied ? "Link copied" : "Copy lender link"}
          </Button>
        )}
        <Button onClick={() => void download()} disabled={busy || !traderId} aria-busy={busy}>
          {busy ? <PixelLoader /> : <Download className="h-4 w-4" strokeWidth={2} />}
          Download PDF
        </Button>
      </div>
    </div>
  );
}

function ErrorPanel({ error, onRetry }: { error: ApiError | null; onRetry: () => void }) {
  return (
    <div className="mx-auto max-w-md py-16 sm:py-24">
      <LedgerSpot quiet className="mb-5" />
      <h1 className="display text-[32px] text-ink">The statement could not be loaded</h1>
      <p className="mt-2 text-ink-2">
        {error?.unreachable ? (
          <>
            The API at <span className="figure text-ink">{API_URL}</span> did not answer. Start it
            with <span className="figure text-ink">make dev</span> and try again.
          </>
        ) : (
          error?.message
        )}
      </p>
      <Button className="mt-5" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

function EmptyPanel() {
  return (
    <div className="mx-auto max-w-md py-16 sm:py-24">
      <LedgerSpot className="mb-5" />
      <h1 className="display text-[32px] text-ink">No statement yet</h1>
      <p className="mt-2 text-ink-2">
        A statement is built from a trader&rsquo;s ledger. Send a first message in the live demo, or
        load sample entries with <span className="figure text-ink">make seed</span>.
      </p>
      <Link
        href="/demo"
        className="mt-5 inline-flex h-11 items-center rounded-control bg-accent px-4 text-sm font-medium text-onaccent transition-colors duration-150 hover:bg-accent-strong sm:h-9"
      >
        Open the live demo
      </Link>
    </div>
  );
}

function StatementSkeleton() {
  return (
    <div role="status" aria-label="Loading the statement">
      <div className="skeleton h-6 w-40" />
      <div className="skeleton mt-4 h-12 w-80 max-w-full" />
      <div className="skeleton mt-8 h-16 w-full" />
      <div className="skeleton mx-auto mt-8 h-[520px] w-full max-w-[860px]" />
    </div>
  );
}
