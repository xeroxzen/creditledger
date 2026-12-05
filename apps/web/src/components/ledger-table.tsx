"use client";

import { Trash2 } from "lucide-react";
import type { Transaction } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatMoney, txTypeLabel } from "@/lib/utils";

function badgeVariant(txType: Transaction["tx_type"]) {
  switch (txType) {
    case "sale":
      return "default";
    case "loan_in":
      return "info";
    case "purchase":
      return "warning";
    case "expense":
    case "loan_out":
      return "danger";
    default:
      return "secondary";
  }
}

export function LedgerTable({
  transactions,
  highlightIds = [],
  onDelete,
}: {
  transactions: Transaction[];
  highlightIds?: string[];
  onDelete?: (id: string) => void;
}) {
  if (!transactions.length) {
    return (
      <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
        No transactions recorded yet. Try sending{" "}
        <span className="font-mono text-emerald-700">&quot;ndatengesa madomasi $12&quot;</span>.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-xs font-medium uppercase tracking-wider text-slate-500">
            <th className="py-2.5 pr-3">Date</th>
            <th className="py-2.5 pr-3">Type</th>
            <th className="py-2.5 pr-3">Item</th>
            <th className="py-2.5 pr-3">Counterparty</th>
            <th className="py-2.5 pr-3 text-right">Amount</th>
            <th className="py-2.5 pr-3 text-right">Conf.</th>
            {onDelete && <th className="py-2.5 text-right">Action</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {transactions.map((tx) => {
            const isHighlighted = highlightIds.includes(tx.id);
            return (
              <tr
                key={tx.id}
                className={
                  isHighlighted
                    ? "bg-emerald-50/90 transition-colors"
                    : "hover:bg-slate-50/70 transition-colors"
                }
              >
                <td className="whitespace-nowrap py-2.5 pr-3 text-xs text-slate-500">
                  {new Date(tx.occurred_at).toLocaleDateString()}
                </td>
                <td className="py-2.5 pr-3">
                  <Badge variant={badgeVariant(tx.tx_type)}>{txTypeLabel(tx.tx_type)}</Badge>
                </td>
                <td className="py-2.5 pr-3 font-medium text-slate-900">
                  {tx.item}
                  {tx.quantity ? (
                    <span className="ml-1.5 text-xs text-slate-400">×{tx.quantity}</span>
                  ) : null}
                </td>
                <td className="py-2.5 pr-3 text-xs text-slate-500">{tx.counterparty || "—"}</td>
                <td className="whitespace-nowrap py-2.5 pr-3 text-right font-semibold text-slate-900">
                  {formatMoney(tx.amount, tx.currency)}
                </td>
                <td className="whitespace-nowrap py-2.5 pr-3 text-right text-xs text-slate-500">
                  {Math.round(tx.confidence * 100)}%
                </td>
                {onDelete && (
                  <td className="py-2.5 text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Delete transaction"
                      onClick={() => onDelete(tx.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-slate-400 hover:text-rose-600" />
                    </Button>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
