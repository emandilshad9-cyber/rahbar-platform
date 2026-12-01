"use client";

import { useState } from "react";
import {
  formatDecimalString,
  formatPKR,
  formatSignedPct,
  formatSignedPKR,
  isNegativeDecimal,
} from "@/lib/formatters";
import type { HoldingValuation } from "@/types/api";

interface HoldingsTableProps {
  holdings: HoldingValuation[];
  isLoading: boolean;
  onAddClick: () => void;
  onDeleteHolding: (holdingId: string) => Promise<void>;
}

export function HoldingsTable({
  holdings,
  isLoading,
  onAddClick,
  onDeleteHolding,
}: HoldingsTableProps) {
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const handleConfirmDelete = async (holdingId: string) => {
    setDeletingId(holdingId);
    setDeleteError(null);
    try {
      await onDeleteHolding(holdingId);
      setConfirmingId(null);
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : "Failed to delete holding.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <section
      aria-label="Portfolio Holdings"
      className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-gray-900">Your Holdings</h2>
          <p className="text-xs text-gray-500">
            Server-valued holdings in PKR
          </p>
        </div>

        <button
          type="button"
          onClick={onAddClick}
          className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
        >
          + Add Holding
        </button>
      </div>

      {deleteError && (
        <div
          role="alert"
          className="mt-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        >
          {deleteError}
        </div>
      )}

      {isLoading ? (
        <div className="mt-4 space-y-3">
          <div className="h-12 animate-pulse rounded bg-gray-100" />
          <div className="h-12 animate-pulse rounded bg-gray-100" />
        </div>
      ) : holdings.length === 0 ? (
        <div className="mt-6 rounded-lg border border-dashed border-gray-300 bg-gray-50 p-8 text-center">
          <h3 className="text-sm font-semibold text-gray-900">No holdings recorded yet</h3>
          <p className="mt-1 text-xs text-gray-500">
            Add your first gold or Shariah-compliant asset holding to track live valuation and
            unrealised P&amp;L.
          </p>
          <button
            type="button"
            onClick={onAddClick}
            className="mt-4 rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800"
          >
            Add Your First Asset
          </button>
        </div>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-left text-sm">
            <thead>
              <tr className="text-xs font-semibold uppercase tracking-wider text-gray-500">
                <th className="py-3 pr-4">Asset</th>
                <th className="px-3 py-3">Quantity</th>
                <th className="px-3 py-3">Purchase Date</th>
                <th className="px-3 py-3">Invested</th>
                <th className="px-3 py-3">Current Value</th>
                <th className="px-3 py-3">Unrealised P&amp;L</th>
                <th className="py-3 pl-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {holdings.map((item) => {
                const loss = isNegativeDecimal(item.unrealised_pl);
                const isConfirming = confirmingId === item.id;
                const isDeleting = deletingId === item.id;

                return (
                  <tr key={item.id} className="hover:bg-gray-50/70">
                    <td className="py-3.5 pr-4 font-medium text-gray-900">
                      <div>{item.asset_class}</div>
                      {item.portfolio_weight_pct && (
                        <div className="text-xs font-normal text-gray-500">
                          Weight: {item.portfolio_weight_pct}%
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-3.5 text-gray-700">
                      <div>
                        {formatDecimalString(item.entered_quantity)} {item.entered_unit}
                      </div>
                      <div className="text-xs text-gray-500">
                        {formatDecimalString(item.quantity_grams)} g
                      </div>
                    </td>
                    <td className="px-3 py-3.5 text-gray-700">{item.purchase_date}</td>
                    <td className="px-3 py-3.5 text-gray-700">
                      {formatPKR(item.total_invested)}
                    </td>
                    <td className="px-3 py-3.5 font-medium text-gray-900">
                      {formatPKR(item.current_value)}
                    </td>
                    <td
                      className={`px-3 py-3.5 font-medium ${
                        loss ? "text-red-600" : "text-emerald-600"
                      }`}
                    >
                      <div>{formatSignedPKR(item.unrealised_pl)}</div>
                      <div className="text-xs">
                        {formatSignedPct(item.unrealised_return_pct)}
                      </div>
                    </td>
                    <td className="py-3.5 pl-3 text-right">
                      {isConfirming ? (
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            disabled={isDeleting}
                            onClick={() => handleConfirmDelete(item.id)}
                            className="rounded bg-red-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-50"
                          >
                            {isDeleting ? "Deleting..." : "Confirm"}
                          </button>
                          <button
                            type="button"
                            disabled={isDeleting}
                            onClick={() => setConfirmingId(null)}
                            className="rounded border border-gray-300 px-2 py-1 text-xs text-gray-700 hover:bg-gray-100"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmingId(item.id)}
                          className="rounded border border-gray-200 px-2.5 py-1 text-xs font-medium text-red-600 hover:bg-red-50"
                        >
                          Delete
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}