'use client';

/**
 * Route guard component for protecting routes.
 * 
 * Handles:
 * - Authentication requirement
 * - Profile completion requirement (has_profile routing)
 * - Loading states
 */

import { useEffect, type ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/contexts/AuthContext';

interface RouteGuardProps {
  children: ReactNode;
  /** Require user to be authenticated */
  requireAuth?: boolean;
  /** Require user to have completed profile */
  requireProfile?: boolean;
  /** Redirect unauthenticated users to this path */
  redirectTo?: string;
}

export function RouteGuard({
  children,
  requireAuth = false,
  requireProfile = false,
  redirectTo = '/login',
}: RouteGuardProps) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;

    // Not authenticated but auth required
    if (requireAuth && !user) {
      router.replace(redirectTo);
      return;
    }

    // Authenticated but profile required and not completed
    if (requireProfile && user && !user.hasProfile) {
      router.replace('/onboarding');
      return;
    }

    // Authenticated with profile, but on onboarding page
    if (user?.hasProfile) {
      const path = window.location.pathname;
      if (path === '/onboarding') {
        router.replace('/dashboard');
      }
    }
  }, [user, loading, requireAuth, requireProfile, redirectTo, router]);

  // Show loading state while determining auth
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-lg">Loading...</div>
      </div>
    );
  }

  // Don't render children if auth check fails
  if (requireAuth && !user) {
    return null;
  }

  // Don't render children if profile check fails
  if (requireProfile && user && !user.hasProfile) {
    return null;
  }

  return <>{children}</>;
}