'use client';

import { Suspense, useEffect, type ReactNode } from 'react';
import { useRouter, useSearchParams, usePathname } from 'next/navigation';
import { useAuth } from '@/contexts/AuthContext';

interface RouteGuardProps {
  children: ReactNode;
  requireAuth?: boolean;
  requireProfile?: boolean;
  requireAdmin?: boolean;
  redirectTo?: string;
}

function RouteGuardInternal({
  children,
  requireAuth = false,
  requireProfile = false,
  requireAdmin = false,
  redirectTo = '/login',
}: RouteGuardProps) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const pathname = usePathname();

  useEffect(() => {
    if (loading) return;

    if (requireAuth && !user) {
      router.replace(redirectTo);
      return;
    }

    if (requireAdmin && (!user || user.role !== 'ADMIN')) {
      router.replace('/dashboard');
      return;
    }

    if (requireProfile && user && !user.hasProfile) {
      router.replace('/onboarding');
      return;
    }

    if (user?.hasProfile) {
      const isEditMode = searchParams.get('mode') === 'edit';
      if (pathname === '/onboarding' && !isEditMode) {
        router.replace('/dashboard');
      }
    }
  }, [user, loading, requireAuth, requireProfile, requireAdmin, redirectTo, router, searchParams, pathname]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-lg">Loading...</div>
      </div>
    );
  }

  if (requireAuth && !user) {
    return null;
  }

  if (requireAdmin && (!user || user.role !== 'ADMIN')) {
    return null;
  }

  if (requireProfile && user && !user.hasProfile) {
    return null;
  }

  return <>{children}</>;
}

export function RouteGuard(props: RouteGuardProps) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center">
          <div className="text-lg">Loading...</div>
        </div>
      }
    >
      <RouteGuardInternal {...props} />
    </Suspense>
  );
}
