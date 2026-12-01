"use client";

import {
  formatIsoDateTime,
  formatPKR,
  formatSignedPct,
  isNegativeDecimal,
} from "@/lib/formatters";
import type { GoldCurrentResponse } from "@/types/api";

interface GoldMarketCardProps {
  gold: GoldCurrentResponse | null;
  isLoading: boolean;
  errorMessage: string | null;
  onRetry: () => void;
}

export function GoldMarketCard({
  gold,
  isLoading,
  errorMessage,
  onRetry,
}: GoldMarketCardProps) {
  if (isLoading) {
    return (
      <section
        aria-label="Gold Market Loading"
        className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
      >
        <div className="h-5 w-44 animate-pulse rounded bg-gray-200" />
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="h-20 animate-pulse rounded-lg bg-gray-100" />
          <div className="h-20 animate-pulse rounded-lg bg-gray-100" />
          <div className="h-20 animate-pulse rounded-lg bg-gray-100" />
        </div>
      </section>
    );
  }

  if (errorMessage) {
    return (
      <section
        aria-label="Gold Market Unavailable"
        className="rounded-xl border border-amber-300 bg-amber-50 p-5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-amber-900">
              Gold Market Feed Temporarily Unavailable
            </h2>
            <p className="mt-1 text-sm text-amber-800">{errorMessage}</p>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="rounded-md bg-amber-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-amber-800"
          >
            Retry Market Feed
          </button>
        </div>
      </section>
    );
  }

  if (!gold) {
    return null;
  }

  return (
    <section
      aria-label="Gold Market Rates"
      className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-gray-900">
            Pakistan Gold Spot Rates (24K)
          </h2>
          <p className="text-xs text-gray-500">
            Price Date: {gold.price_date} - Updated: {formatIsoDateTime(gold.fetched_at)} - Source:{" "}
            {gold.source}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {gold.is_stale && (
            <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
              Stale Quote
            </span>
          )}
          <button
            type="button"
            onClick={onRetry}
            className="rounded-md border border-gray-300 bg-white px-2.5 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50"
          >
            Refresh
          </button>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-amber-100 bg-amber-50/60 p-4">
          <p className="text-xs font-medium text-amber-900">Per Tola (11.664g)</p>
          <p className="mt-1 text-xl font-bold text-gray-900">
            {formatPKR(gold.pkr_per_tola)}
          </p>
        </div>

        <div className="rounded-lg border border-gray-100 bg-gray-50 p-4">
          <p className="text-xs font-medium text-gray-600">Per 10 Grams</p>
          <p className="mt-1 text-xl font-bold text-gray-900">
            {formatPKR(gold.pkr_per_10g)}
          </p>
        </div>

        <div className="rounded-lg border border-gray-100 bg-gray-50 p-4">
          <p className="text-xs font-medium text-gray-600">Per Gram</p>
          <p className="mt-1 text-xl font-bold text-gray-900">
            {formatPKR(gold.pkr_per_gram)}
          </p>
        </div>
      </div>

      {gold.changes.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {gold.changes.map((item) => (
            <div
              key={item.window}
              className="rounded-md border border-gray-200 bg-white px-3 py-1.5 text-xs"
            >
              <span className="font-semibold text-gray-700">{item.window}: </span>
              {item.available && item.change_pct ? (
                <span
                  className={
                    isNegativeDecimal(item.change_pct)
                      ? "font-medium text-red-600"
                      : "font-medium text-emerald-600"
                  }
                >
                  {formatSignedPct(item.change_pct)}
                </span>
              ) : (
                <span className="text-gray-400">N/A</span>
              )}
            </div>
          ))}
        </div>
      )}

      {gold.disclaimer && (
        <p className="mt-3 text-xs text-gray-500">{gold.disclaimer}</p>
      )}
    </section>
  );
}