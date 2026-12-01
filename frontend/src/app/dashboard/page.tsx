'use client';

/**
 * Dashboard page placeholder.
 * Users are redirected here when has_profile is true.
 */

import { useAuth } from '@/contexts/AuthContext';
import { RouteGuard } from '@/components/auth';

export default function DashboardPage() {
  const { user, signOut } = useAuth();

  const handleSignOut = async () => {
    await signOut();
  };

  return (
    <RouteGuard requireAuth requireProfile>
      <main className="flex min-h-screen flex-col p-6">
        <header className="flex items-center justify-between border-b pb-4">
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-600">
              {user?.email ?? 'User'}
            </span>
            <button
              onClick={handleSignOut}
              className="rounded-md bg-gray-100 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-200"
              type="button"
            >
              Sign out
            </button>
          </div>
        </header>

        <div className="mt-8 flex-1">
          <div className="rounded-md bg-blue-50 p-4 text-blue-800">
            <p className="text-sm">
              Dashboard content coming soon. This is a placeholder page.
            </p>
          </div>
        </div>
      </main>
    </RouteGuard>
  );
}