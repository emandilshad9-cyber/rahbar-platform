'use client';

export const dynamic = 'force-dynamic';


import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { RouteGuard } from "@/components/auth";
import {
  AddHoldingModal,
  GoldMarketCard,
  GoldHistoryChart,
  HoldingsTable,
  PortfolioOverviewCards,
  ProfileSummaryBanner,
} from "@/components/dashboard";
import { useAuth } from "@/contexts/AuthContext";
import { ApiError } from "@/lib/api-client";
import {
  createHolding,
  deleteHolding,
  getCurrentGoldPrice,
  getPortfolioSummary,
  getProfile,
} from "@/lib/api";
import type {
  GoldCurrentResponse,
  HoldingCreateRequest,
  HoldingCreateResponse,
  PortfolioSummaryResponse,
  ProfileResponse,
} from "@/types/api";

export default function DashboardPage() {
  const router = useRouter();
  const { user, signOut } = useAuth();

  const [profile, setProfile] = useState<ProfileResponse | null>(null);
  const [isProfileLoading, setIsProfileLoading] = useState(true);

  const [gold, setGold] = useState<GoldCurrentResponse | null>(null);
  const [isGoldLoading, setIsGoldLoading] = useState(true);
  const [goldError, setGoldError] = useState<string | null>(null);

  const [portfolio, setPortfolio] = useState<PortfolioSummaryResponse | null>(null);
  const [isPortfolioLoading, setIsPortfolioLoading] = useState(true);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);

  const [rateLimitMessage, setRateLimitMessage] = useState<string | null>(null);
  const [holdingWarnings, setHoldingWarnings] = useState<string[]>([]);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);

  const handleCommonApiError = useCallback(
    (err: unknown): boolean => {
      if (err instanceof ApiError) {
        if (err.body.error.code === "PROFILE_REQUIRED" || err.status === 404) {
          router.replace("/onboarding");
          return true;
        }
        if (err.isRateLimited) {
          const waitText = err.retryAfter
            ? ` Please retry in ${err.retryAfter} seconds.`
            : " Please retry shortly.";
          setRateLimitMessage(`Rate limit reached.${waitText}`);
          return true;
        }
      }
      return false;
    },
    [router]
  );

  const loadProfile = useCallback(async () => {
    setIsProfileLoading(true);
    try {
      const data = await getProfile();
      setProfile(data);
    } catch (err) {
      handleCommonApiError(err);
    } finally {
      setIsProfileLoading(false);
    }
  }, [handleCommonApiError]);

  const loadGold = useCallback(async () => {
    setIsGoldLoading(true);
    setGoldError(null);
    try {
      const data = await getCurrentGoldPrice();
      setGold(data);
    } catch (err) {
      if (!handleCommonApiError(err)) {
        setGoldError(
          err instanceof Error ? err.message : "Unable to load latest gold rates."
        );
      }
    } finally {
      setIsGoldLoading(false);
    }
  }, [handleCommonApiError]);

  const loadPortfolio = useCallback(async () => {
    setIsPortfolioLoading(true);
    setPortfolioError(null);
    try {
      const data = await getPortfolioSummary();
      setPortfolio(data);
    } catch (err) {
      if (!handleCommonApiError(err)) {
        setPortfolioError(
          err instanceof Error ? err.message : "Unable to load portfolio valuation."
        );
      }
    } finally {
      setIsPortfolioLoading(false);
    }
  }, [handleCommonApiError]);

  useEffect(() => {
    void Promise.all([loadProfile(), loadGold(), loadPortfolio()]);
  }, [loadProfile, loadGold, loadPortfolio]);

  const handleAddHolding = async (
    payload: HoldingCreateRequest
  ): Promise<HoldingCreateResponse> => {
    const response = await createHolding(payload);
    if (response.warnings.includes("PRICE_DEVIATION")) {
      setHoldingWarnings([
        "Holding added: buy price deviates significantly from historical market rates.",
      ]);
    } else {
      setHoldingWarnings([]);
    }
    await loadPortfolio();
    return response;
  };

  const handleDeleteHolding = async (holdingId: string): Promise<void> => {
    const updatedPortfolio = await deleteHolding(holdingId);
    setPortfolio(updatedPortfolio);
  };

  const handleSignOut = async () => {
    await signOut();
  };

  return (
    <RouteGuard requireAuth requireProfile>
      <main className="min-h-screen bg-gray-50 p-6">
        <div className="mx-auto max-w-6xl space-y-6">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-gray-200 pb-4">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Rahbar Dashboard</h1>
              <p className="text-xs text-gray-500">
                Shariah-Compliant Gold &amp; Asset Portfolio Overview
              </p>
            </div>
            <div className="flex items-center gap-4">
              {user?.role === 'ADMIN' && (
                <Link
                  href="/admin"
                  className="rounded-md border border-purple-600 bg-purple-600 px-4 py-2 text-sm font-medium text-white hover:bg-purple-700"
                >
                  Admin Console
                </Link>
              )}
              <Link
                href="/chat"
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                Ask Shariah Advisor
              </Link>
              <span className="text-sm text-gray-600">{user?.email ?? "User"}</span>
              <button
                onClick={handleSignOut}
                className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-100"
                type="button"
              >
                Sign out
              </button>
            </div>
          </header>

          {rateLimitMessage && (
            <div
              role="alert"
              className="flex items-center justify-between rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900"
            >
              <span>{rateLimitMessage}</span>
              <button
                type="button"
                onClick={() => setRateLimitMessage(null)}
                className="text-xs font-medium underline"
              >
                Dismiss
              </button>
            </div>
          )}

          {holdingWarnings.map((warning) => (
            <div
              key={warning}
              role="status"
              className="flex items-center justify-between rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900"
            >
              <span>{warning}</span>
              <button
                type="button"
                onClick={() => setHoldingWarnings([])}
                className="text-xs font-medium underline"
              >
                Dismiss
              </button>
            </div>
          ))}

          <ProfileSummaryBanner profile={profile} isLoading={isProfileLoading} />

          <GoldMarketCard
            gold={gold}
            isLoading={isGoldLoading}
            errorMessage={goldError}
            onRetry={loadGold}
          />

          <GoldHistoryChart />

          <PortfolioOverviewCards
            portfolio={portfolio}
            isLoading={isPortfolioLoading}
            errorMessage={portfolioError}
            onRetry={loadPortfolio}
          />

          <HoldingsTable
            holdings={portfolio?.holdings ?? []}
            isLoading={isPortfolioLoading}
            onAddClick={() => setIsAddModalOpen(true)}
            onDeleteHolding={handleDeleteHolding}
          />
        </div>

        <AddHoldingModal
          isOpen={isAddModalOpen}
          onClose={() => setIsAddModalOpen(false)}
          onSubmitHolding={handleAddHolding}
        />
      </main>
    </RouteGuard>
  );
}