'use client';

/**
 * Onboarding page placeholder.
 * Users are redirected here when has_profile is false.
 */

import { useAuth } from '@/contexts/AuthContext';
import { RouteGuard } from '@/components/auth';

export default function OnboardingPage() {
  const { user, signOut } = useAuth();

  const handleSignOut = async () => {
    await signOut();
  };

  const welcomeText = user?.email ? `, ${user.email}` : '';

  return (
    <RouteGuard requireAuth>
      <main className="flex min-h-screen flex-col items-center justify-center p-6">
        <div className="w-full max-w-md space-y-8 text-center">
          <h1 className="text-3xl font-bold">Complete Your Profile</h1>
          <p className="text-gray-600">
            Welcome{welcomeText}! Let&apos;s set up your financial profile.
          </p>
          
          <div className="rounded-md bg-yellow-50 p-4 text-yellow-800">
            <p className="text-sm">
              Onboarding wizard coming soon. This is a placeholder page.
            </p>
          </div>

          <button
            onClick={handleSignOut}
            className="text-sm text-gray-500 hover:text-gray-700 hover:underline"
            type="button"
          >
            Sign out
          </button>
        </div>
      </main>
    </RouteGuard>
  );
}