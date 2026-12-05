"use client";

import { useEffect, useRef, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import type { Transaction, TransactionUpdate, TxType } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { LedgerSpot } from "@/components/ui/marks";
import { cn, formatDay, formatMoney, isMoneyIn, parseApiDate, txTypeLabel } from "@/lib/utils";

const TX_TYPES: TxType[] = ["sale", "purchase", "expense", "loan_in", "loan_out"];

type RowMode = { id: string; kind: "edit" | "confirm-delete" } | null;

function errorText(err: unknown): string {
  return err instanceof Error ? err.message : "Something went wrong";
}

function EditForm({
  tx,
  scope,
  onSave,
  onCancel,
  onDelete,
}: {
  tx: Transaction;
  /** Keeps field ids unique, because the phone list and the table are both in the page. */
  scope: "list" | "table";
  onSave: (changes: TransactionUpdate) => Promise<void>;
  onCancel: () => void;
  onDelete?: () => Promise<void>;
}) {
  const [txType, setTxType] = useState<TxType>(tx.tx_type);
  const [item, setItem] = useState(tx.item);
  const [counterparty, setCounterparty] = useState(tx.counterparty ?? "");
  const [amount, setAmount] = useState(tx.amount);
  const [currency, setCurrency] = useState(tx.currency);
  const [busy, setBusy] = useState<"save" | "delete" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<{ item?: string; amount?: string }>({});
  const itemRef = useRef<HTMLInputElement>(null);
  const amountRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    itemRef.current?.focus();
  }, []);

  const submit = async () => {
    const cleanAmount = amount.trim().replace(/,/g, "");
    const parsed = Number(cleanAmount);
    const problems: { item?: string; amount?: string } = {};
    if (!item.trim()) problems.item = "Say what was sold or bought";
    if (!cleanAmount || Number.isNaN(parsed) || parsed <= 0) {
      problems.amount = "Enter an amount above zero";
    }
    setFieldError(problems);
    if (problems.item) {
      itemRef.current?.focus();
      return;
    }
    if (problems.amount) {
      amountRef.current?.focus();
      return;
    }

    setBusy("save");
    setError(null);
    try {
      await onSave({
        tx_type: txType,
        item: item.trim(),
        counterparty: counterparty.trim() || null,
        amount: parsed.toFixed(2),
        currency,
      });
    } catch (err) {
      setError(errorText(err));
      setBusy(null);
    }
  };

  const remove = async () => {
    if (!onDelete) return;
    setBusy("delete");
    setError(null);
    try {
      await onDelete();
    } catch (err) {
      setError(errorText(err));
      setBusy(null);
    }
  };

  const id = `edit-${scope}-${tx.id}`;

  return (
    <form
      noValidate
      aria-label={`Edit entry: ${tx.item}`}
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape") onCancel();
      }}
      className="py-3"
    >
      <div className="grid grid-cols-2 gap-x-3 gap-y-3 md:grid-cols-[120px_minmax(0,1.4fr)_minmax(0,1fr)_120px_92px]">
        <label className="label block" htmlFor={`${id}-type`}>
          Type
          <Select
            id={`${id}-type`}
            className="mt-1"
            value={txType}
            onChange={(e) => setTxType(e.target.value as TxType)}
          >
            {TX_TYPES.map((t) => (
              <option key={t} value={t}>
                {txTypeLabel(t)}
              </option>
            ))}
          </Select>
        </label>
        <label className="label col-span-2 block md:col-span-1" htmlFor={`${id}-item`}>
          Item
          <Input
            id={`${id}-item`}
            ref={itemRef}
            className="mt-1"
            value={item}
            maxLength={160}
            aria-invalid={Boolean(fieldError.item)}
            aria-describedby={fieldError.item ? `${id}-item-error` : undefined}
            onChange={(e) => setItem(e.target.value)}
          />
          {fieldError.item && (
            <span id={`${id}-item-error`} className="mt-1 block text-out">
              {fieldError.item}
            </span>
          )}
        </label>
        <label className="label col-span-2 block md:col-span-1" htmlFor={`${id}-party`}>
          Customer or supplier
          <Input
            id={`${id}-party`}
            className="mt-1"
            value={counterparty}
            maxLength={120}
            onChange={(e) => setCounterparty(e.target.value)}
          />
        </label>
        <label className="label block" htmlFor={`${id}-amount`}>
          Amount
          <Input
            id={`${id}-amount`}
            ref={amountRef}
            className="figure mt-1 text-right"
            inputMode="decimal"
            value={amount}
            aria-invalid={Boolean(fieldError.amount)}
            aria-describedby={fieldError.amount ? `${id}-amount-error` : undefined}
            onChange={(e) => setAmount(e.target.value)}
          />
          {fieldError.amount && (
            <span id={`${id}-amount-error`} className="mt-1 block text-out">
              {fieldError.amount}
            </span>
          )}
        </label>
        <label className="label block" htmlFor={`${id}-currency`}>
          Currency
          <Select
            id={`${id}-currency`}
            className="mt-1"
            value={currency}
            onChange={(e) => setCurrency(e.target.value as Transaction["currency"])}
          >
            <option value="USD">USD</option>
            <option value="ZiG">ZiG</option>
          </Select>
        </label>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button type="submit" size="sm" disabled={busy !== null} aria-busy={busy === "save"}>
          Save changes
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel} disabled={busy !== null}>
          Cancel
        </Button>
        {onDelete && (
          <Button
            variant="danger"
            size="sm"
            className="ml-auto sm:hidden"
            onClick={() => void remove()}
            disabled={busy !== null}
            aria-busy={busy === "delete"}
          >
            Delete entry
          </Button>
        )}
        {error && (
          <p role="alert" className="w-full text-[13px] text-out sm:ml-2 sm:w-auto">
            Not saved. {error}
          </p>
        )}
      </div>
    </form>
  );
}

function ConfirmDelete({
  tx,
  onDelete,
  onCancel,
}: {
  tx: Transaction;
  onDelete: () => Promise<void>;
  onCancel: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const keepRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    keepRef.current?.focus();
  }, []);

  return (
    <div
      role="group"
      aria-label="Confirm delete"
      className="flex flex-wrap items-center gap-x-3 gap-y-2 py-2"
      onKeyDown={(e) => {
        if (e.key === "Escape") onCancel();
      }}
    >
      <p className="min-w-0 flex-1 text-ink">
        Delete {tx.item}, <span className="figure">{formatMoney(tx.amount, tx.currency)}</span>, from
        the ledger?
      </p>
      {error && (
        <p role="alert" className="text-[13px] text-out">
          Not deleted. {error}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          variant="danger"
          size="sm"
          disabled={busy}
          aria-busy={busy}
          onClick={async () => {
            setBusy(true);
            setError(null);
            try {
              await onDelete();
            } catch (err) {
              setError(errorText(err));
              setBusy(false);
            }
          }}
        >
          Delete entry
        </Button>
        <Button ref={keepRef} variant="ghost" size="sm" disabled={busy} onClick={onCancel}>
          Keep it
        </Button>
      </div>
    </div>
  );
}

function EntryName({ tx, fresh }: { tx: Transaction; fresh: boolean }) {
  return (
    <>
      <span className="text-ink">{tx.item}</span>
      {tx.quantity ? <span className="figure ml-1.5 text-[12px] text-ink-3">×{tx.quantity}</span> : null}
      {fresh && <span className="figure ml-2 bg-ink px-1.5 py-0.5 text-[10px] uppercase tracking-[0.04em] text-paper">New</span>}
    </>
  );
}

export function LedgerTable({
  transactions,
  highlightIds = [],
  onUpdate,
  onDelete,
  showConfidence = false,
  pageSize = 25,
  heading,
  className,
}: {
  /** Printed at the head of the receipt, like the shop name on a till roll. */
  heading?: string;
  transactions: Transaction[];
  highlightIds?: string[];
  onUpdate?: (id: string, changes: TransactionUpdate) => Promise<void>;
  onDelete?: (id: string) => Promise<void>;
  showConfidence?: boolean;
  pageSize?: number;
  className?: string;
}) {
  const [mode, setMode] = useState<RowMode>(null);
  const [visible, setVisible] = useState(pageSize);
  const editable = Boolean(onUpdate && onDelete);

  if (!transactions.length) {
    return (
      <div className={cn("receipt", className)}>
      <div className="paper sheet px-4 py-10 text-center">
        <LedgerSpot quiet className="mx-auto mb-4" />
        <p className="font-medium text-ink">No entries yet</p>
        <p className="mx-auto mt-1 max-w-sm text-[13px] text-ink-2">
          The first one appears here when the trader sends a message such as{" "}
          <span className="figure text-ink">ndatengesa madomasi $12</span>
        </p>
      </div>
      </div>
    );
  }

  const rows = transactions.slice(0, visible);
  const remaining = transactions.length - rows.length;
  const columnCount = 5 + (showConfidence ? 1 : 0) + (editable ? 1 : 0);
  const close = () => setMode(null);

  const save = (tx: Transaction) => async (changes: TransactionUpdate) => {
    await onUpdate?.(tx.id, changes);
    close();
  };
  const remove = (tx: Transaction) => async () => {
    await onDelete?.(tx.id);
    close();
  };

  return (
    <div className={cn("receipt flex min-h-0 flex-col", className)}>
    <div className="paper sheet min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-contain">
      {heading && (
        <div className="border-b border-dashed border-line-strong px-4 pb-3 pt-4 text-center">
          <p className="figure text-[12px] uppercase tracking-[0.14em] text-ink">{heading}</p>
          <p className="figure mt-0.5 text-[11px] text-ink-3">
            Self-reported by trader, AI-structured
          </p>
        </div>
      )}
      {/* Phone widths: one line per entry, amount signed on the right. */}
      <ul className="divide-y divide-line sm:hidden">
        {rows.map((tx) => {
          const fresh = highlightIds.includes(tx.id);
          const moneyIn = isMoneyIn(tx.tx_type);
          const editing = mode?.id === tx.id;
          const summaryRow = (
            <span className="flex w-full items-center gap-3 py-2.5 text-left">
              <span className="min-w-0 flex-1">
                <span className="block truncate">
                  <EntryName tx={tx} fresh={fresh} />
                </span>
                <span className="block truncate text-[12px] leading-4 text-ink-2">
                  <span className="figure">{formatDay(parseApiDate(tx.occurred_at))}</span>
                  {" · "}
                  {txTypeLabel(tx.tx_type)}
                  {tx.counterparty ? ` · ${tx.counterparty}` : ""}
                  {tx.is_edited ? " · Edited" : ""}
                </span>
              </span>
              <span className={cn("figure shrink-0 text-right", moneyIn ? "text-ink" : "text-neg")}>
                <span className="sr-only">{moneyIn ? "Money in" : "Money out"} </span>
                <span aria-hidden="true">{moneyIn ? "+" : "−"}</span>
                {formatMoney(tx.amount, tx.currency)}
              </span>
            </span>
          );
          return (
            <li key={tx.id} className={cn("px-4", fresh && "row-fresh")}>
              {editing && editable ? (
                <EditForm tx={tx} scope="list" onSave={save(tx)} onCancel={close} onDelete={remove(tx)} />
              ) : editable ? (
                <button
                  type="button"
                  className="block w-full"
                  aria-label={`Edit ${tx.item}, ${formatMoney(tx.amount, tx.currency)}`}
                  onClick={() => setMode({ id: tx.id, kind: "edit" })}
                >
                  {summaryRow}
                </button>
              ) : (
                summaryRow
              )}
            </li>
          );
        })}
      </ul>

      {/* Wider screens: a cashbook with money in and money out in their own columns. */}
      <table className="hidden w-full table-fixed border-collapse text-left sm:table [&_td:first-child]:pl-4 [&_td:last-child]:pr-4 [&_th:first-child]:pl-4 [&_th:last-child]:pr-4 [&_th]:sticky [&_th]:top-0 [&_th]:z-10 [&_th]:bg-surface [&_th]:shadow-[inset_0_-1px_0_var(--line-strong)]">
        <colgroup>
          <col className="w-[88px]" />
          <col />
          <col className="w-[92px]" />
          <col className="w-[112px]" />
          <col className={showConfidence || editable ? "w-[112px]" : "w-[128px]"} />
          {showConfidence && <col className={editable ? "w-[116px]" : "w-[132px]"} />}
          {editable && <col className="w-[96px]" />}
        </colgroup>
        <thead>
          <tr className="text-[12px] leading-4 text-ink-2">
            <th scope="col" className="py-2.5 pr-3 font-medium">
              Date
            </th>
            <th scope="col" className="py-2.5 pr-3 font-medium">
              Entry
            </th>
            <th scope="col" className="py-2.5 pr-3 font-medium">
              Type
            </th>
            <th scope="col" className="py-2.5 pl-3 text-right font-medium">
              Money in
            </th>
            <th scope="col" className="py-2.5 pl-3 text-right font-medium">
              Money out
            </th>
            {showConfidence && (
              <th scope="col" className="py-2.5 pl-3 text-right font-medium">
                AI confidence
              </th>
            )}
            {editable && (
              <th scope="col" className="py-2">
                <span className="sr-only">Actions</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((tx) => {
            const fresh = highlightIds.includes(tx.id);
            const moneyIn = isMoneyIn(tx.tx_type);
            const amount = formatMoney(tx.amount, tx.currency);

            if (mode?.id === tx.id && editable) {
              return (
                <tr key={tx.id} className="border-b border-line bg-wash last:border-0">
                  <td colSpan={columnCount} className="px-3">
                    {mode.kind === "edit" ? (
                      <EditForm tx={tx} scope="table" onSave={save(tx)} onCancel={close} />
                    ) : (
                      <ConfirmDelete tx={tx} onDelete={remove(tx)} onCancel={close} />
                    )}
                  </td>
                </tr>
              );
            }

            return (
              <tr
                key={tx.id}
                className={cn(
                  "h-[41px] border-b border-line last:border-0",
                  fresh ? "row-fresh" : "transition-colors duration-150 hover:bg-wash",
                )}
              >
                <td className="figure whitespace-nowrap py-2 pr-3 text-[13px] text-ink-2">
                  {formatDay(parseApiDate(tx.occurred_at))}
                </td>
                <td className="truncate py-2 pr-3" title={tx.counterparty ? `${tx.item}, ${tx.counterparty}` : tx.item}>
                  <EntryName tx={tx} fresh={fresh} />
                  {tx.counterparty && <span className="ml-2 text-ink-3">{tx.counterparty}</span>}
                </td>
                <td className="whitespace-nowrap py-2 pr-3 text-ink-2">{txTypeLabel(tx.tx_type)}</td>
                <td className="figure whitespace-nowrap py-2 pl-3 text-right text-ink">
                  {moneyIn ? amount : ""}
                </td>
                <td className="figure whitespace-nowrap py-2 pl-3 text-right text-neg">
                  {moneyIn ? "" : `−${amount}`}
                </td>
                {showConfidence && (
                  <td className="whitespace-nowrap py-2 pl-3 text-right text-[13px] text-ink-3">
                    {tx.is_edited ? (
                      "Edited by hand"
                    ) : (
                      <span className="figure">{Math.round(tx.confidence * 100)}%</span>
                    )}
                  </td>
                )}
                {editable && (
                  <td className="py-0 text-right">
                    <span className="inline-flex text-ink-3">
                      <button
                        type="button"
                        aria-label={`Edit ${tx.item}, ${amount}`}
                        title="Edit"
                        onClick={() => setMode({ id: tx.id, kind: "edit" })}
                        className="flex h-9 w-9 items-center justify-center rounded-control transition-colors duration-150 hover:bg-wash hover:text-ink"
                      >
                        <Pencil className="h-4 w-4" strokeWidth={1.5} />
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete ${tx.item}, ${amount}`}
                        title="Delete"
                        onClick={() => setMode({ id: tx.id, kind: "confirm-delete" })}
                        className="flex h-9 w-9 items-center justify-center rounded-control transition-colors duration-150 hover:bg-wash hover:text-out"
                      >
                        <Trash2 className="h-4 w-4" strokeWidth={1.5} />
                      </button>
                    </span>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>

      <div className="flex min-h-[44px] items-center justify-between gap-3 border-t border-dashed border-line-strong px-4 py-1.5">
        <p className="text-[13px] text-ink-2">
          {remaining > 0 ? (
            <>
              Showing <span className="figure text-ink">{rows.length}</span> of{" "}
              <span className="figure text-ink">{transactions.length}</span> entries, newest first
            </>
          ) : (
            <>
              <span className="figure text-ink">{transactions.length}</span>{" "}
              {transactions.length === 1 ? "entry" : "entries"}, newest first
            </>
          )}
        </p>
        {remaining > 0 && (
          <Button variant="outline" size="sm" onClick={() => setVisible((n) => n + pageSize)}>
            Show {Math.min(pageSize, remaining)} more
          </Button>
        )}
      </div>
    </div>
    </div>
  );
}
