'use client';

export const dynamic = 'force-dynamic';


import { Suspense, useState, useEffect, useCallback } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/contexts/AuthContext';
import { RouteGuard } from '@/components/auth';
import { getProfile, saveProfile } from '@/lib/api/profile';
import { ApiError } from '@/lib/api-client';
import { FinancialProfileUpsertSchema } from '@/lib/schemas/api';
import type { Horizon, RiskTolerance, ProfileResponse } from '@/types/api';

const RISK_OPTIONS: { value: RiskTolerance; title: string; desc: string }[] = [
  {
    value: 'CONSERVATIVE',
    title: 'Conservative',
    desc: 'Capital preservation first with steady, lower-volatility Shariah-compliant assets.',
  },
  {
    value: 'MODERATE',
    title: 'Moderate',
    desc: 'Balanced mix of stability and long-term purchasing power protection.',
  },
  {
    value: 'GROWTH',
    title: 'Growth',
    desc: 'Higher long-term wealth accumulation accepting short-term market swings.',
  },
];

const HORIZON_OPTIONS: { value: Horizon; title: string; desc: string }[] = [
  {
    value: 'SHORT_TERM',
    title: 'Short Term (1-3 Years)',
    desc: 'Near-term liquidity needs, emergency buffer, or upcoming major expenses.',
  },
  {
    value: 'MEDIUM_TERM',
    title: 'Medium Term (3-7 Years)',
    desc: 'Medium-range milestones such as home, education, or business expansion.',
  },
  {
    value: 'LONG_TERM',
    title: 'Long Term (7+ Years)',
    desc: 'Compounding generational wealth and retirement security.',
  },
];

function formatPkr(value: string): string {
  const num = Number(value);
  if (!Number.isFinite(num)) return 'PKR 0';
  return `PKR ${num.toLocaleString('en-PK')}`;
}

function OnboardingPageInternal() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, signOut, refreshUser } = useAuth();
  const isEditMode = searchParams.get('mode') === 'edit';

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [monthlyIncome, setMonthlyIncome] = useState('');
  const [monthlyExpenses, setMonthlyExpenses] = useState('');
  const [dependents, setDependents] = useState('0');
  const [existingSavings, setExistingSavings] = useState('');
  const [riskTolerance, setRiskTolerance] = useState<RiskTolerance>('MODERATE');
  const [horizon, setHorizon] = useState<Horizon>('MEDIUM_TERM');

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(isEditMode);

  const loadExistingProfile = useCallback(async () => {
    if (!isEditMode) return;
    setLoading(true);
    try {
      const profile: ProfileResponse = await getProfile();
      setMonthlyIncome(profile.monthly_income);
      setMonthlyExpenses(profile.monthly_expenses);
      setDependents(String(profile.dependents));
      setExistingSavings(profile.existing_savings);
      setRiskTolerance(profile.risk_tolerance);
      setHorizon(profile.horizon);
    } catch {
    } finally {
      setLoading(false);
    }
  }, [isEditMode]);

  useEffect(() => {
    void loadExistingProfile();
  }, [loadExistingProfile]);

  const validateStepOne = (): boolean => {
    const parsed = FinancialProfileUpsertSchema.safeParse({
      monthly_income: monthlyIncome === '' ? NaN : Number(monthlyIncome),
      monthly_expenses: monthlyExpenses === '' ? NaN : Number(monthlyExpenses),
      dependents: dependents === '' ? NaN : Number(dependents),
      existing_savings: existingSavings === '' ? NaN : Number(existingSavings),
      risk_tolerance: riskTolerance,
      horizon,
    });

    if (parsed.success) {
      setFieldErrors({});
      return true;
    }

    const errors: Record<string, string> = {};
    for (const issue of parsed.error.issues) {
      const key = String(issue.path[0] ?? 'form');
      if (!errors[key]) {
        errors[key] = issue.message;
      }
    }
    setFieldErrors(errors);
    return false;
  };

  const handleNextFromStepOne = () => {
    if (validateStepOne()) {
      setStep(2);
    }
  };

  const handleSubmit = async () => {
    setSubmitError(null);

    const parsed = FinancialProfileUpsertSchema.safeParse({
      monthly_income: Number(monthlyIncome),
      monthly_expenses: Number(monthlyExpenses),
      dependents: Number(dependents),
      existing_savings: Number(existingSavings),
      risk_tolerance: riskTolerance,
      horizon,
    });

    if (!parsed.success) {
      setSubmitError('Please review your entries and fix any validation errors.');
      setStep(1);
      validateStepOne();
      return;
    }

    setSubmitting(true);
    try {
      await saveProfile(parsed.data);
      await refreshUser();
      router.replace('/dashboard');
    } catch (err) {
      if (err instanceof ApiError) {
        setSubmitError(err.body.error.message || 'Unable to save financial profile.');
      } else {
        setSubmitError('Network error while saving your profile. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <RouteGuard requireAuth>
        <main className="flex min-h-screen items-center justify-center bg-gray-50">
          <div className="text-lg">Loading profile...</div>
        </main>
      </RouteGuard>
    );
  }

  return (
    <RouteGuard requireAuth>
      <main className="min-h-screen bg-gray-50 px-4 py-10">
        <div className="mx-auto max-w-2xl rounded-xl border border-gray-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-6 flex items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">
                {isEditMode ? 'Edit Profile' : `Step ${step} of 3`}
              </p>
              <h1 className="mt-1 text-2xl font-bold text-gray-900">
                {isEditMode ? 'Update Your Financial Profile' : 'Complete Your Financial Profile'}
              </h1>
              <p className="mt-1 text-sm text-gray-600">
                {user?.email ? `Signed in as ${user.email}` : 'Personalize your Shariah-compliant investment guidance.'}
              </p>
            </div>
            {isEditMode ? (
              <Link
                href="/dashboard"
                className="text-sm text-gray-500 hover:text-gray-800 hover:underline"
              >
                Cancel
              </Link>
            ) : (
              <button
                onClick={() => signOut()}
                className="text-sm text-gray-500 hover:text-gray-800 hover:underline"
                type="button"
              >
                Sign out
              </button>
            )}
          </div>

          {!isEditMode && (
            <div className="mb-8 grid grid-cols-3 gap-2" aria-label="Onboarding progress">
              {[1, 2, 3].map((idx) => (
                <div
                  key={idx}
                  className={`h-2 rounded-full transition-colors ${
                    idx <= step ? 'bg-emerald-600' : 'bg-gray-200'
                  }`}
                />
              ))}
            </div>
          )}

          {step === 1 && (
            <div className="space-y-5">
              <h2 className="text-lg font-semibold text-gray-900">
                {isEditMode ? 'Monthly Cash Flow & Savings' : '1. Monthly Cash Flow & Savings'}
              </h2>

              <div>
                <label htmlFor="monthly_income" className="block text-sm font-medium text-gray-700">
                  Monthly Income (PKR)
                </label>
                <input
                  id="monthly_income"
                  type="number"
                  min="1"
                  step="any"
                  placeholder="e.g. 250000"
                  value={monthlyIncome}
                  onChange={(e) => setMonthlyIncome(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-gray-900 focus:border-emerald-600 focus:outline-none"
                />
                {fieldErrors.monthly_income && (
                  <p className="mt-1 text-xs text-red-600">{fieldErrors.monthly_income}</p>
                )}
              </div>

              <div>
                <label htmlFor="monthly_expenses" className="block text-sm font-medium text-gray-700">
                  Monthly Expenses (PKR)
                </label>
                <input
                  id="monthly_expenses"
                  type="number"
                  min="0"
                  step="any"
                  placeholder="e.g. 140000"
                  value={monthlyExpenses}
                  onChange={(e) => setMonthlyExpenses(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-gray-900 focus:border-emerald-600 focus:outline-none"
                />
                {fieldErrors.monthly_expenses && (
                  <p className="mt-1 text-xs text-red-600">{fieldErrors.monthly_expenses}</p>
                )}
              </div>

              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                <div>
                  <label htmlFor="existing_savings" className="block text-sm font-medium text-gray-700">
                    Existing Liquid Savings (PKR)
                  </label>
                  <input
                    id="existing_savings"
                    type="number"
                    min="0"
                    step="any"
                    placeholder="e.g. 500000"
                    value={existingSavings}
                    onChange={(e) => setExistingSavings(e.target.value)}
                    className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-gray-900 focus:border-emerald-600 focus:outline-none"
                  />
                  {fieldErrors.existing_savings && (
                    <p className="mt-1 text-xs text-red-600">{fieldErrors.existing_savings}</p>
                  )}
                </div>

                <div>
                  <label htmlFor="dependents" className="block text-sm font-medium text-gray-700">
                    Financial Dependents (0-20)
                  </label>
                  <input
                    id="dependents"
                    type="number"
                    min="0"
                    max="20"
                    step="1"
                    value={dependents}
                    onChange={(e) => setDependents(e.target.value)}
                    className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-gray-900 focus:border-emerald-600 focus:outline-none"
                  />
                  {fieldErrors.dependents && (
                    <p className="mt-1 text-xs text-red-600">{fieldErrors.dependents}</p>
                  )}
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={handleNextFromStepOne}
                  className="rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-emerald-700"
                >
                  Continue to Risk &amp; Horizon
                </button>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-6">
              <div>
                <h2 className="text-lg font-semibold text-gray-900">
                  {isEditMode ? 'Risk Tolerance' : '2. Risk Tolerance'}
                </h2>
                <div className="mt-3 space-y-2.5">
                  {RISK_OPTIONS.map((opt) => (
                    <label
                      key={opt.value}
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 transition-colors ${
                        riskTolerance === opt.value
                          ? 'border-emerald-600 bg-emerald-50/60'
                          : 'border-gray-200 hover:border-gray-300'
                      }`}
                    >
                      <input
                        type="radio"
                        name="risk_tolerance"
                        value={opt.value}
                        checked={riskTolerance === opt.value}
                        onChange={() => setRiskTolerance(opt.value)}
                        className="mt-1"
                      />
                      <div>
                        <div className="text-sm font-semibold text-gray-900">{opt.title}</div>
                        <div className="text-xs text-gray-600">{opt.desc}</div>
                      </div>
                    </label>
                  ))}
                </div>
              </div>

              <div>
                <h2 className="text-lg font-semibold text-gray-900">Investment Horizon</h2>
                <div className="mt-3 space-y-2.5">
                  {HORIZON_OPTIONS.map((opt) => (
                    <label
                      key={opt.value}
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 transition-colors ${
                        horizon === opt.value
                          ? 'border-emerald-600 bg-emerald-50/60'
                          : 'border-gray-200 hover:border-gray-300'
                      }`}
                    >
                      <input
                        type="radio"
                        name="horizon"
                        value={opt.value}
                        checked={horizon === opt.value}
                        onChange={() => setHorizon(opt.value)}
                        className="mt-1"
                      />
                      <div>
                        <div className="text-sm font-semibold text-gray-900">{opt.title}</div>
                        <div className="text-xs text-gray-600">{opt.desc}</div>
                      </div>
                    </label>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Back
                </button>
                <button
                  type="button"
                  onClick={() => setStep(3)}
                  className="rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-emerald-700"
                >
                  Review Summary
                </button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-gray-900">
                {isEditMode ? 'Review & Confirm Changes' : '3. Review & Confirm Profile'}
              </h2>

              <dl className="divide-y divide-gray-200 rounded-lg border border-gray-200 bg-gray-50 px-4">
                <div className="flex justify-between py-3 text-sm">
                  <dt className="text-gray-600">Monthly Income</dt>
                  <dd className="font-semibold text-gray-900">{formatPkr(monthlyIncome)}</dd>
                </div>
                <div className="flex justify-between py-3 text-sm">
                  <dt className="text-gray-600">Monthly Expenses</dt>
                  <dd className="font-semibold text-gray-900">{formatPkr(monthlyExpenses)}</dd>
                </div>
                <div className="flex justify-between py-3 text-sm">
                  <dt className="text-gray-600">Existing Savings</dt>
                  <dd className="font-semibold text-gray-900">{formatPkr(existingSavings)}</dd>
                </div>
                <div className="flex justify-between py-3 text-sm">
                  <dt className="text-gray-600">Dependents</dt>
                  <dd className="font-semibold text-gray-900">{dependents}</dd>
                </div>
                <div className="flex justify-between py-3 text-sm">
                  <dt className="text-gray-600">Risk Tolerance</dt>
                  <dd className="font-semibold text-gray-900">{riskTolerance}</dd>
                </div>
                <div className="flex justify-between py-3 text-sm">
                  <dt className="text-gray-600">Investment Horizon</dt>
                  <dd className="font-semibold text-gray-900">{horizon.replace('_', ' ')}</dd>
                </div>
              </dl>

              {submitError && (
                <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                  {submitError}
                </div>
              )}

              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  disabled={submitting}
                  className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                >
                  Back
                </button>
                <button
                  type="button"
                  onClick={handleSubmit}
                  disabled={submitting}
                  className="rounded-lg bg-emerald-600 px-6 py-2.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {submitting ? 'Saving...' : isEditMode ? 'Save Changes' : 'Complete Setup'}
                </button>
              </div>
            </div>
          )}
        </div>
      </main>
    </RouteGuard>
  );
}

export default function OnboardingPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-gray-50">
          <div className="text-lg">Loading...</div>
        </main>
      }
    >
      <OnboardingPageInternal />
    </Suspense>
  );
}
