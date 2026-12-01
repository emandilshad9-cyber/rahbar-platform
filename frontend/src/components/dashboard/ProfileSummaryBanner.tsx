"use client";

import Link from "next/link";
import { formatDecimalString, formatPKR } from "@/lib/formatters";
import type { ProfileResponse } from "@/types/api";

interface ProfileSummaryBannerProps {
  profile: ProfileResponse | null;
  isLoading: boolean;
}

function getInvestmentReadinessGuidance(
  profile: ProfileResponse
): { status: string; message: string; colorClass: string } {
  const emergencyRatio = Number(profile.emergency_ratio);

  if (emergencyRatio < 1) {
    return {
      status: "Liquidity Priority Active",
      message: `Your emergency reserve is at ${formatDecimalString(profile.emergency_ratio)}x of your target. Focus on building your liquid emergency reserve to ${formatPKR(profile.recommended_emergency_reserve)} before allocating surplus into gold or higher-volatility assets.`,
      colorClass: "bg-amber-50 border-amber-200 text-amber-900",
    };
  }

  const { risk_tolerance, horizon } = profile;

  let guidance = "";

  if (risk_tolerance === "CONSERVATIVE") {
    if (horizon === "SHORT_TERM") {
      guidance =
        "Your Conservative + Short-Term profile suits stable, liquid Shariah-compliant assets. Consider high-liquidity Islamic savings accounts and minimal gold allocation for near-term needs.";
    } else if (horizon === "MEDIUM_TERM") {
      guidance =
        "Your Conservative + Medium-Term profile favors steady, lower-volatility growth. Consider a balanced mix of Islamic savings, stable Sukuk funds, and modest gold allocation for capital preservation.";
    } else {
      guidance =
        "Your Conservative + Long-Term profile emphasizes capital preservation with steady returns. Consider diversified Shariah-compliant income funds, modest gold allocation, and long-horizon Sukuk for stability.";
    }
  } else if (risk_tolerance === "MODERATE") {
    if (horizon === "SHORT_TERM") {
      guidance =
        "Your Moderate + Short-Term profile balances stability with moderate growth. Consider a mix of liquid Islamic accounts, modest equity exposure, and tactical gold allocation for near-term goals.";
    } else if (horizon === "MEDIUM_TERM") {
      guidance =
        "Your Moderate + Medium-Term profile supports balanced diversification. Consider a blend of Shariah-compliant equity funds, Islamic bonds, and gold allocation for purchasing power protection over 3-7 years.";
    } else {
      guidance =
        "Your Moderate + Long-Term profile enables diversified growth with controlled risk. Consider a balanced portfolio of Shariah-compliant equities, Sukuk, real assets, and gold for long-term wealth building.";
    }
  } else {
    if (horizon === "SHORT_TERM") {
      guidance =
        "Your Growth + Short-Term profile accepts near-term volatility for higher potential returns. Consider tactical allocation to Shariah-compliant growth equities, sector funds, and selective gold exposure.";
    } else if (horizon === "MEDIUM_TERM") {
      guidance =
        "Your Growth + Medium-Term profile targets higher wealth accumulation over 3-7 years. Consider growth-oriented Shariah-compliant equity funds, emerging sector exposure, and strategic gold allocation.";
    } else {
      guidance =
        "Your Growth + Long-Term profile maximizes compounding and generational wealth. Consider diversified Shariah-compliant growth equities, real estate, business ventures, and gold as a long-term hedge and store of value.";
    }
  }

  return {
    status: "Profile-Based Investment Readiness",
    message: guidance,
    colorClass: "bg-emerald-50 border-emerald-200 text-emerald-900",
  };
}

export function ProfileSummaryBanner({
  profile,
  isLoading,
}: ProfileSummaryBannerProps) {
  if (isLoading) {
    return (
      <section
        aria-label="Financial Profile Summary Loading"
        className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
      >
        <div className="h-5 w-48 animate-pulse rounded bg-gray-200" />
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="h-14 animate-pulse rounded-lg bg-gray-100" />
          <div className="h-14 animate-pulse rounded-lg bg-gray-100" />
          <div className="h-14 animate-pulse rounded-lg bg-gray-100" />
        </div>
      </section>
    );
  }

  if (!profile) {
    return null;
  }

  const readinessGuidance = getInvestmentReadinessGuidance(profile);

  return (
    <section
      aria-label="Financial Profile Summary"
      className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wide text-gray-500">
            Financial Profile Baseline
          </h2>
          <p className="mt-0.5 text-xs text-gray-500">
            Risk: <span className="font-medium text-gray-800">{profile.risk_tolerance}</span> -
            Horizon: <span className="font-medium text-gray-800">{profile.horizon}</span>
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-medium ${
              profile.liquidity_priority
                ? "bg-amber-100 text-amber-800"
                : "bg-emerald-100 text-emerald-800"
            }`}
          >
            {profile.liquidity_priority ? "Liquidity Priority Active" : "Emergency Reserve Funded"}
          </span>
          <Link
            href="/onboarding?mode=edit"
            className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
          >
            Edit Profile
          </Link>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg bg-gray-50 p-3.5">
          <p className="text-xs text-gray-500">Monthly Investable Surplus</p>
          <p className="mt-1 text-lg font-semibold text-gray-900">
            {formatPKR(profile.investable_surplus)}
          </p>
        </div>

        <div className="rounded-lg bg-gray-50 p-3.5">
          <p className="text-xs text-gray-500">Recommended Emergency Reserve</p>
          <p className="mt-1 text-lg font-semibold text-gray-900">
            {formatPKR(profile.recommended_emergency_reserve)}
          </p>
        </div>

        <div className="rounded-lg bg-gray-50 p-3.5">
          <p className="text-xs text-gray-500">Emergency Reserve Coverage Ratio</p>
          <p className="mt-1 text-lg font-semibold text-gray-900">
            {profile.emergency_ratio ? `${formatDecimalString(profile.emergency_ratio)}x` : "N/A"}
          </p>
        </div>
      </div>

      <div className={`mt-4 rounded-lg border p-4 ${readinessGuidance.colorClass}`}>
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            <h3 className="text-sm font-semibold">{readinessGuidance.status}</h3>
            <p className="mt-1.5 text-sm leading-relaxed">{readinessGuidance.message}</p>
          </div>
        </div>
        <div className="mt-3">
          <Link
            href="/chat"
            className="inline-flex items-center gap-1.5 text-sm font-medium hover:underline"
          >
            Ask Shariah Advisor About My Profile
            <svg
              className="h-4 w-4"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M9 5l7 7-7 7"
              />
            </svg>
          </Link>
        </div>
      </div>
    </section>
  );
}
