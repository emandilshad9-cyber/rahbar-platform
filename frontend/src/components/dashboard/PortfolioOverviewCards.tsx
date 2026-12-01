"use client";

import {
  formatDecimalString,
  formatPKR,
  formatSignedPct,
  formatSignedPKR,
  isNegativeDecimal,
} from "@/lib/formatters";
import type { PortfolioSummaryResponse } from "@/types/api";

interface PortfolioOverviewCardsProps {
  portfolio: PortfolioSummaryResponse | null;
  isLoading: boolean;
  errorMessage: string | null;
  onRetry: () => void;
}

export function PortfolioOverviewCards({
  portfolio,
  isLoading,
  errorMessage,
  onRetry,
}: PortfolioOverviewCardsProps) {
  if (isLoading) {
    return (
      <section
        aria-label="Portfolio Overview Loading"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <div className="h-24 animate-pulse rounded-xl bg-gray-200" />
        <div className="h-24 animate-pulse rounded-xl bg-gray-200" />
        <div className="h-24 animate-pulse rounded-xl bg-gray-200" />
        <div className="h-24 animate-pulse rounded-xl bg-gray-200" />
      </section>
    );
  }

  if (errorMessage) {
    return (
      <section
        aria-label="Portfolio Valuation Unavailable"
        className="rounded-xl border border-amber-300 bg-amber-50 p-5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-amber-900">
              Portfolio Valuation Unavailable
            </h2>
            <p className="mt-1 text-sm text-amber-800">{errorMessage}</p>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="rounded-md bg-amber-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-amber-800"
          >
            Retry Portfolio
          </button>
        </div>
      </section>
    );
  }

  if (!portfolio) {
    return null;
  }

  const isLoss = isNegativeDecimal(portfolio.net_pl);

  return (
    <section
      aria-label="Portfolio Valuation Overview"
      className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
    >
      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
          Total Invested
        </p>
        <p className="mt-2 text-xl font-bold text-gray-900">
          {formatPKR(portfolio.total_invested)}
        </p>
        <p className="mt-1 text-xs text-gray-500">
          {portfolio.holdings_count} {portfolio.holdings_count === 1 ? "holding" : "holdings"}
        </p>
      </div>

      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
          Current Valuation
        </p>
        <p className="mt-2 text-xl font-bold text-gray-900">
          {formatPKR(portfolio.current_value)}
        </p>
        <p className="mt-1 text-xs text-gray-500">
          {portfolio.price_meta ? `Source: ${portfolio.price_meta.source}` : "Live valuation"}
        </p>
      </div>

      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
          Net Unrealised P&amp;L
        </p>
        <p
          className={`mt-2 text-xl font-bold ${
            isLoss ? "text-red-600" : "text-emerald-600"
          }`}
        >
          {formatSignedPKR(portfolio.net_pl)}
        </p>
        <p
          className={`mt-1 text-xs font-medium ${
            isLoss ? "text-red-600" : "text-emerald-600"
          }`}
        >
          {formatSignedPct(portfolio.net_pl_pct)}
        </p>
      </div>

      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
          Total Gold Weight
        </p>
        <p className="mt-2 text-xl font-bold text-gray-900">
          {formatDecimalString(portfolio.total_tola)} Tola
        </p>
        <p className="mt-1 text-xs text-gray-500">
          {formatDecimalString(portfolio.total_grams)} g
        </p>
      </div>
    </section>
  );
}