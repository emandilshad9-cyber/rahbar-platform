import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import DashboardPage from "./page";
import { ApiError } from "@/lib/api-client";
import {
  createHolding,
  deleteHolding,
  getCurrentGoldPrice,
  getGoldHistory,
  getPortfolioSummary,
  getProfile,
} from "@/lib/api";

const mockReplace = jest.fn();
const mockSignOut = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mockReplace }),
}));

import { useAuth } from "@/contexts/AuthContext";

jest.mock("@/contexts/AuthContext", () => ({
  useAuth: jest.fn(),
}));

jest.mock("@/lib/api", () => {
  const mockHistory = {
    range: "3M" as const,
    start_date: "2026-09-01",
    end_date: "2026-12-01",
    count: 3,
    points: [
      { date: "2026-09-01", pkr_per_tola: "270000.00", pkr_per_10g: "231500.00" },
      { date: "2026-10-01", pkr_per_tola: "275000.00", pkr_per_10g: "235800.00" },
      { date: "2026-11-01", pkr_per_tola: "280000.00", pkr_per_10g: "240100.00" },
    ],
  };

  return {
    getProfile: jest.fn(),
    getCurrentGoldPrice: jest.fn(),
    getGoldHistory: jest.fn(() => Promise.resolve(mockHistory)),
    getPortfolioSummary: jest.fn(),
    createHolding: jest.fn(),
    deleteHolding: jest.fn(),
  };
});

const sampleProfile = {
  monthly_income: "300000.00",
  monthly_expenses: "150000.00",
  dependents: 2,
  existing_savings: "900000.00",
  risk_tolerance: "MODERATE" as const,
  horizon: "LONG_TERM" as const,
  investable_surplus: "150000.00",
  recommended_emergency_reserve: "900000.00",
  emergency_ratio: "1.00",
  liquidity_priority: false,
  updated_at: "2026-11-30T15:00:00Z",
};

const sampleGold = {
  pkr_per_tola: "285000.00",
  pkr_per_10g: "244340.00",
  pkr_per_gram: "24434.00",
  usd_per_oz: "2650.00",
  usd_pkr: "278.50",
  price_date: "2026-12-01",
  fetched_at: "2026-12-01T03:00:00Z",
  source: "LIVE_API" as const,
  is_stale: false,
  changes: [
    {
      window: "7D",
      available: true,
      reason: null,
      from_date: "2026-11-24",
      from_price: "280000.00",
      to_price: "285000.00",
      change_pct: "1.79",
    },
  ],
  high_365d: "290000.00",
  low_365d: "215000.00",
};

const samplePortfolio = {
  total_invested: "500000.00",
  current_value: "570000.00",
  net_pl: "70000.00",
  net_pl_pct: "14.00",
  total_grams: "23.328",
  total_tola: "2.00",
  holdings_count: 1,
  holdings: [
    {
      id: "holding-1",
      asset_class: "GOLD" as const,
      entered_quantity: "2",
      entered_unit: "TOLA" as const,
      entered_price_pkr: "250000.00",
      purchase_date: "2026-10-15",
      quantity_grams: "23.328",
      quantity_tola: "2.00",
      buy_price_per_gram: "21433.47",
      total_invested: "500000.00",
      current_value: "570000.00",
      unrealised_pl: "70000.00",
      unrealised_return_pct: "14.00",
      portfolio_weight_pct: "100.00",
    },
  ],
  allocation: [
    {
      asset_class: "GOLD" as const,
      current_value: "570000.00",
      weight_pct: "100.00",
    },
  ],
  price_meta: {
    pkr_per_gram: "24434.00",
    fetched_at: "2026-12-01T03:00:00Z",
    source: "LIVE_API" as const,
    is_stale: false,
  },
};

const sampleGoldHistory = {
  range: "3M" as const,
  start_date: "2026-09-01",
  end_date: "2026-12-01",
  count: 3,
  points: [
    { date: "2026-09-01", pkr_per_tola: "270000.00", pkr_per_10g: "231500.00" },
    { date: "2026-10-01", pkr_per_tola: "275000.00", pkr_per_10g: "235800.00" },
    { date: "2026-11-01", pkr_per_tola: "280000.00", pkr_per_10g: "240100.00" },
  ],
};

describe("DashboardPage", () => {
  beforeEach(() => {
    jest.resetAllMocks(); (getGoldHistory as jest.Mock).mockResolvedValue({ range: '3M', start_date: '2026-09-01', end_date: '2026-12-01', count: 2, points: [{ date: '2026-09-01', pkr_per_tola: '270000.00', pkr_per_10g: '231480.00' }, { date: '2026-12-01', pkr_per_tola: '285000.00', pkr_per_10g: '244340.00' }] });
    jest.clearAllTimers();
    jest.restoreAllMocks();
    (useAuth as jest.Mock).mockReturnValue({
      user: {
        id: "11111111-1111-1111-1111-111111111111",
        email: "investor@rahbar.pk",
        role: "USER",
        hasProfile: true,
      },
      loading: false,
      error: null,
      signOut: mockSignOut,
      refreshUser: jest.fn(),
    });
  });

  afterEach(() => {
    cleanup();
    jest.clearAllTimers();
  });

  it("does not show Admin Console link for regular users", async () => {
    (getProfile as jest.Mock).mockResolvedValue(sampleProfile);
    (getCurrentGoldPrice as jest.Mock).mockResolvedValue(sampleGold);
    (getPortfolioSummary as jest.Mock).mockResolvedValue(samplePortfolio);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);

    render(<DashboardPage />);

    await waitFor(
      () => {
        expect(screen.getByText("PKR 285,000.00")).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    expect(screen.queryByRole("link", { name: /Admin Console/i })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Ask Shariah Advisor/i })).toBeInTheDocument();
  });

  it("shows Admin Console link for ADMIN users", async () => {
    (useAuth as jest.Mock).mockReturnValue({
      user: {
        id: "admin-123",
        email: "admin@rahbar.pk",
        role: "ADMIN",
        hasProfile: true,
      },
      loading: false,
      error: null,
      signOut: mockSignOut,
      refreshUser: jest.fn(),
    });

    (getProfile as jest.Mock).mockResolvedValue(sampleProfile);
    (getCurrentGoldPrice as jest.Mock).mockResolvedValue(sampleGold);
    (getPortfolioSummary as jest.Mock).mockResolvedValue(samplePortfolio);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);

    render(<DashboardPage />);

    await waitFor(
      () => {
        expect(screen.getByText("PKR 285,000.00")).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    const adminLink = screen.getByRole("link", { name: /Admin Console/i });
    expect(adminLink).toBeInTheDocument();
    expect(adminLink).toHaveAttribute("href", "/admin");
  });

  it("renders profile baseline, live gold rates, and portfolio valuation", async () => {
    (getProfile as jest.Mock).mockResolvedValue(sampleProfile);
    (getCurrentGoldPrice as jest.Mock).mockResolvedValue(sampleGold);
    (getPortfolioSummary as jest.Mock).mockResolvedValue(samplePortfolio);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);

    render(<DashboardPage />);

    expect(await screen.findByText("PKR 285,000.00")).toBeInTheDocument();
    expect(screen.getAllByText("PKR 500,000.00").length).toBeGreaterThan(0);
    expect(screen.getAllByText("+PKR 70,000.00").length).toBeGreaterThan(0);
    expect(screen.getByText("2.00 Tola")).toBeInTheDocument();
  });

  it("redirects to /onboarding when backend responds with 403 PROFILE_REQUIRED", async () => {
    const profileRequiredErr = new ApiError(403, {
      error: {
        code: "PROFILE_REQUIRED",
        message: "Complete financial profile first",
        request_id: "req-403",
        details: [],
      },
    });
    (getProfile as jest.Mock).mockRejectedValue(profileRequiredErr);
    (getCurrentGoldPrice as jest.Mock).mockResolvedValue(sampleGold);
    (getPortfolioSummary as jest.Mock).mockRejectedValue(profileRequiredErr);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);

    render(<DashboardPage />);

    await waitFor(() => {
      expect(mockReplace).toHaveBeenCalledWith("/onboarding");
    });
  });

  it("degrades gracefully on 503 PRICE_UNAVAILABLE and retries market feed on click", async () => {
    const unavailableErr = new ApiError(503, {
      error: {
        code: "PRICE_UNAVAILABLE",
        message: "Upstream gold feed temporarily offline",
        request_id: "req-503",
        details: [],
      },
    });
    (getProfile as jest.Mock).mockResolvedValue(sampleProfile);
    (getCurrentGoldPrice as jest.Mock)
      .mockRejectedValueOnce(unavailableErr)
      .mockResolvedValue(sampleGold);
    (getPortfolioSummary as jest.Mock).mockResolvedValue(samplePortfolio);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);

    render(<DashboardPage />);

    await waitFor(
      () => {
        expect(screen.getByText(/Gold Market Feed Temporarily Unavailable/i)).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    expect(screen.getAllByText("PKR 500,000.00").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: /Retry Market Feed/i }));

    await waitFor(
      () => {
        expect(screen.getByText("PKR 285,000.00")).toBeInTheDocument();
      },
      { timeout: 5000 }
    );
  });

  it("maps 422 validation field errors inside AddHoldingModal", async () => {
    (getProfile as jest.Mock).mockResolvedValue(sampleProfile);
    (getCurrentGoldPrice as jest.Mock).mockResolvedValue(sampleGold);
    (getPortfolioSummary as jest.Mock).mockResolvedValue(samplePortfolio);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);
    (createHolding as jest.Mock).mockRejectedValueOnce(
      new ApiError(422, {
        error: {
          code: "VALIDATION_ERROR",
          message: "Invalid holding input",
          request_id: "req-422",
          details: [
            {
              field: "body.purchase_date",
              issue: "Purchase date cannot be in the future",
            },
          ],
        },
      })
    );

    render(<DashboardPage />);

    fireEvent.click(await screen.findByRole("button", { name: /\+ Add Holding/i }));

    fireEvent.change(screen.getByLabelText(/Quantity/i), { target: { value: "1.5" } });
    fireEvent.change(screen.getByLabelText(/Buy Price/i), { target: { value: "280000" } });
    fireEvent.change(screen.getByLabelText(/Purchase Date/i), {
      target: { value: "2026-12-01" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Save Holding/i }));

    expect(
      await screen.findByText("Purchase date cannot be in the future")
    ).toBeInTheDocument();
  });

  it("deletes a holding after confirmation and refreshes portfolio", async () => {
    (getProfile as jest.Mock).mockResolvedValue(sampleProfile);
    (getCurrentGoldPrice as jest.Mock).mockResolvedValue(sampleGold);
    (getGoldHistory as jest.Mock).mockResolvedValue(sampleGoldHistory);
    (getPortfolioSummary as jest.Mock)
      .mockResolvedValueOnce(samplePortfolio)
      .mockResolvedValueOnce({
        ...samplePortfolio,
        holdings_count: 0,
        holdings: [],
      });
    (deleteHolding as jest.Mock).mockResolvedValueOnce(undefined);

    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Delete$/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Delete$/i }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Confirm$/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Confirm$/i }));

    await waitFor(() => {
      expect(deleteHolding).toHaveBeenCalledWith("holding-1");
    });
    expect(await screen.findByText(/No holdings recorded yet/i)).toBeInTheDocument();
  });
});