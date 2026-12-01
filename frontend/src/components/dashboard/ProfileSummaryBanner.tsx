"use client";

import Link from "next/link";
import { formatDecimalString, formatPKR } from "@/lib/formatters";
import type { ProfileResponse } from "@/types/api";

interface ProfileSummaryBannerProps {
  profile: ProfileResponse | null;
  isLoading: boolean;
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
    </section>
  );
}