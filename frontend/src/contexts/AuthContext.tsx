'use client';

/**
 * Authentication context providing user state and auth methods.
 *
 * Handles:
 * - Firebase authentication state
 * - Backend user sync (POST /auth/sync)
 * - has_profile-based routing
 * - 401 loop prevention & Strict Mode deduplication
 */

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  useMemo,
  useRef,
  type ReactNode,
} from 'react';
import type { User as FirebaseUser } from 'firebase/auth';
import { useRouter } from 'next/navigation';
import type { AuthSyncResponse, UserRole } from '@/types/api';
import { setTokenProvider, setUnauthorizedHandler, setTokenRefresher, ApiError } from '@/lib/api-client';
import { syncUser } from '@/lib/api/auth';
import { onAuthChange, getIdToken } from '@/lib/firebase/auth';

export interface AuthUser {
  id: string;
  email: string | null;
  role: UserRole;
  hasProfile: boolean;
  firebaseUser: FirebaseUser;
}

export interface AuthState {
  user: AuthUser | null;
  loading: boolean;
  error: Error | null;
}

export interface AuthContextValue extends AuthState {
  signInWithGoogle: () => Promise<void>;
  signInWithEmail: (email: string, password: string) => Promise<void>;
  signUpWithEmail: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const router = useRouter();
  const signOutInProgressRef = useRef(false);
  const [state, setState] = useState<AuthState>({
    user: null,
    loading: true,
    error: null,
  });

  const inFlightSyncRef = useRef<Promise<AuthSyncResponse> | null>(null);

  const syncWithBackend = useCallback(async (firebaseUser: FirebaseUser): Promise<AuthUser | null> => {
    try {
      if (!inFlightSyncRef.current) {
        inFlightSyncRef.current = syncUser().finally(() => {
          inFlightSyncRef.current = null;
        });
      }
      const response: AuthSyncResponse = await inFlightSyncRef.current;

      return {
        id: response.user_id,
        email: response.email,
        role: response.role,
        hasProfile: response.has_profile,
        firebaseUser,
      };
    } catch (err) {
      if (err instanceof ApiError && err.isUnauthenticated) {
        const { signOut } = await import('@/lib/firebase/auth');
        await signOut();
        return null;
      }
      throw err;
    }
  }, []);

  const handleSignOut = useCallback(async () => {
    if (signOutInProgressRef.current) {
      return;
    }
    signOutInProgressRef.current = true;
    try {
      const { signOut } = await import('@/lib/firebase/auth');
      await signOut();
    } catch {
      // Ignore sign out errors
    } finally {
      signOutInProgressRef.current = false;
    }
    setState({ user: null, loading: false, error: null });
    router.replace('/login');
  }, [router]);

  useEffect(() => {
    const getToken = async (): Promise<string | null> => {
      if (!state.user?.firebaseUser) {
        return getIdToken();
      }
      try {
        return state.user.firebaseUser.getIdToken(false);
      } catch {
        return state.user.firebaseUser.getIdToken();
      }
    };
    const refreshToken = async (): Promise<string | null> => {
      if (!state.user?.firebaseUser) {
        return null;
      }
      try {
        return await state.user.firebaseUser.getIdToken(true);
      } catch {
        return null;
      }
    };
    setTokenProvider(getToken);
    setTokenRefresher(refreshToken);
    setUnauthorizedHandler(handleSignOut);
  }, [state.user, handleSignOut]);

  useEffect(() => {
    let mounted = true;
    let unsubscribe: (() => void) | undefined;

    try {
      setTokenProvider(getIdToken);
      unsubscribe = onAuthChange(async (firebaseUser) => {
        if (!mounted) return;

        if (firebaseUser) {
          try {
            setState(prev => ({ ...prev, loading: true, error: null }));
            const user = await syncWithBackend(firebaseUser);
            if (mounted) {
              setState({ user, loading: false, error: null });
            }
          } catch (err) {
            if (mounted) {
              setState({
                user: null,
                loading: false,
                error: err instanceof Error ? err : new Error('Failed to sync user'),
              });
            }
          }
        } else {
          if (mounted) {
            setState({ user: null, loading: false, error: null });
          }
        }
      });
    } catch (err) {
      if (mounted) {
        setState({
          user: null,
          loading: false,
          error: err instanceof Error ? err : new Error('Failed to initialize auth'),
        });
      }
    }

    return () => {
      mounted = false;
      unsubscribe?.();
    };
  }, [syncWithBackend]);

  const handleSignInWithGoogle = useCallback(async () => {
    setState(prev => ({ ...prev, loading: true, error: null }));
    try {
      const { signInWithGoogle } = await import('@/lib/firebase/auth');
      await signInWithGoogle();
    } catch (err) {
      setState(prev => ({
        ...prev,
        loading: false,
        error: err instanceof Error ? err : new Error('Sign in failed'),
      }));
      throw err;
    }
  }, []);

  const handleSignInWithEmail = useCallback(async (email: string, password: string) => {
    setState(prev => ({ ...prev, error: null }));
    try {
      const { signInWithEmail } = await import('@/lib/firebase/auth');
      await signInWithEmail(email, password);
    } catch (err) {
      setState(prev => ({
        ...prev,
        loading: false,
        error: err instanceof Error ? err : new Error('Sign in failed'),
      }));
      throw err;
    }
  }, []);

  const handleSignUpWithEmail = useCallback(async (email: string, password: string) => {
    setState(prev => ({ ...prev, loading: true, error: null }));
    try {
      const { signUpWithEmail } = await import('@/lib/firebase/auth');
      await signUpWithEmail(email, password);
    } catch (err) {
      setState(prev => ({
        ...prev,
        loading: false,
        error: err instanceof Error ? err : new Error('Sign up failed'),
      }));
      throw err;
    }
  }, []);

  const refreshUser = useCallback(async () => {
    if (!state.user?.firebaseUser) {
      return;
    }

    try {
      const user = await syncWithBackend(state.user.firebaseUser);
      if (user) {
        setState(prev => ({ ...prev, user }));
      }
    } catch (err) {
      setState(prev => ({
        ...prev,
        error: err instanceof Error ? err : new Error('Failed to refresh user'),
      }));
    }
  }, [state.user?.firebaseUser, syncWithBackend]);

  const value = useMemo<AuthContextValue>(() => ({
    ...state,
    signInWithGoogle: handleSignInWithGoogle,
    signInWithEmail: handleSignInWithEmail,
    signUpWithEmail: handleSignUpWithEmail,
    signOut: handleSignOut,
    refreshUser,
  }), [state, handleSignInWithGoogle, handleSignInWithEmail, handleSignUpWithEmail, handleSignOut, refreshUser]);

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

const ssrFallback: AuthContextValue = {
  user: null,
  loading: true,
  error: null,
  signInWithGoogle: async () => {},
  signInWithEmail: async () => {},
  signUpWithEmail: async () => {},
  signOut: async () => {},
  refreshUser: async () => {},
};

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    return ssrFallback;
  }
  return context;
}