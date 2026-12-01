import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import OnboardingPage from './page';
import { saveProfile } from '@/lib/api/profile';

const mockReplace = jest.fn();
const mockRefreshUser = jest.fn();
const mockSignOut = jest.fn();
const mockSearchParams = new URLSearchParams();

jest.mock('next/navigation', () => ({
  useRouter: () => ({ replace: mockReplace }),
  useSearchParams: () => mockSearchParams,
  usePathname: () => '/onboarding',
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: '11111111-1111-1111-1111-111111111111',
      email: 'investor@rahbar.pk',
      role: 'USER',
      hasProfile: false,
    },
    loading: false,
    error: null,
    signOut: mockSignOut,
    refreshUser: mockRefreshUser,
  }),
}));

jest.mock('@/lib/api/profile', () => ({
  saveProfile: jest.fn(),
  getProfile: jest.fn(),
}));

describe('OnboardingPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockSearchParams.delete('mode');
  });

  it('validates step 1 fields before advancing to step 2', () => {
    render(<OnboardingPage />);

    fireEvent.click(screen.getByRole('button', { name: /Continue to Risk & Horizon/i }));

    expect(screen.getByText(/Monthly income is required/i)).toBeInTheDocument();
    expect(screen.queryByText(/2\. Risk Tolerance/i)).not.toBeInTheDocument();
  });

  it('completes all 3 steps, submits profile, refreshes user, and redirects to dashboard', async () => {
    (saveProfile as jest.Mock).mockResolvedValueOnce({
      id: '22222222-2222-2222-2222-222222222222',
      user_id: '11111111-1111-1111-1111-111111111111',
      monthly_income: '250000.00',
      monthly_expenses: '140000.00',
      dependents: 2,
      existing_savings: '500000.00',
      risk_tolerance: 'GROWTH',
      horizon: 'LONG_TERM',
      updated_at: '2026-11-30T15:00:00Z',
    });

    render(<OnboardingPage />);

    fireEvent.change(screen.getByLabelText(/Monthly Income/i), { target: { value: '250000' } });
    fireEvent.change(screen.getByLabelText(/Monthly Expenses/i), { target: { value: '140000' } });
    fireEvent.change(screen.getByLabelText(/Existing Liquid Savings/i), { target: { value: '500000' } });
    fireEvent.change(screen.getByLabelText(/Financial Dependents/i), { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: /Continue to Risk & Horizon/i }));

    expect(screen.getByText(/2\. Risk Tolerance/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: /Growth/i }));
    fireEvent.click(screen.getByRole('radio', { name: /Long Term/i }));
    fireEvent.click(screen.getByRole('button', { name: /Review Summary/i }));

    expect(screen.getByText(/3\. Review & Confirm Profile/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Complete Setup/i }));

    await waitFor(() => {
      expect(saveProfile).toHaveBeenCalledWith({
        monthly_income: 250000,
        monthly_expenses: 140000,
        dependents: 2,
        existing_savings: 500000,
        risk_tolerance: 'GROWTH',
        horizon: 'LONG_TERM',
      });
    });

    expect(mockRefreshUser).toHaveBeenCalled();
    expect(mockReplace).toHaveBeenCalledWith('/dashboard');
  });
});