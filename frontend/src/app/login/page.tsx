'use client';

import { useEffect, useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/contexts/AuthContext';

export default function LoginPage() {
  const { user, loading, error, signInWithGoogle, signInWithEmail } = useAuth();
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && user) {
      if (user.hasProfile) { router.replace('/dashboard'); }
      else { router.replace('/onboarding'); }
    }
  }, [user, loading, router]);

  const handleGoogleSignIn = useCallback(async () => {
    setIsSubmitting(true);
    setFormError(null);
    try { await signInWithGoogle(); } catch { }
    finally { setIsSubmitting(false); }
  }, [signInWithGoogle]);

  const handleEmailSignIn = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!email.trim()) { setFormError('Email is required'); return; }
    if (!password) { setFormError('Password is required'); return; }
    setIsSubmitting(true);
    try { await signInWithEmail(email, password); }
    catch (err) {
      let message = 'Sign in failed';
      if (err instanceof Error) {
        const code = err.message.match(/auth\/([^)]+)/)?.[1];
        if (code === 'the-service-is-currently-unavailable' || code === 'network-request-failed') {
          message = 'Network error. Please check your connection and try again.';
        } else if (code === 'too-many-requests') {
          message = 'Too many attempts. Please try again later.';
        } else if (code === 'wrong-password' || code === 'user-not-found') {
          message = 'Invalid email or password.';
        } else {
          message = err.message;
        }
      }
      setFormError(message);
    } finally { setIsSubmitting(false); }
  }, [email, password, signInWithEmail]);

  if (loading) {
    return (
      <main className="flex min-h-screen flex-col items-center justify-center p-6">
        <div className="text-lg" role="status" aria-live="polite">Loading...</div>
      </main>
    );
  }

  const displayError = formError ?? error?.message;

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-6">
      <div className="w-full max-w-md space-y-8">
        <div className="text-center">
          <h1 className="text-3xl font-bold">Welcome to Rahbar</h1>
          <p className="mt-2 text-gray-600">Sign in to continue</p>
        </div>
        {displayError && (
          <div className="rounded-md bg-red-50 p-4 text-red-700" role="alert" aria-live="assertive">{displayError}</div>
        )}
        <form onSubmit={handleEmailSignIn} noValidate className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-gray-700">Email address</label>
            <input id="email" name="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} disabled={isSubmitting} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2" />
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-medium text-gray-700">Password</label>
            <input id="password" name="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} disabled={isSubmitting} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2" />
          </div>
          <button type="submit" disabled={isSubmitting} className="w-full rounded-md bg-blue-600 px-4 py-2 text-white">{isSubmitting ? 'Signing in...' : 'Sign in'}</button>
        </form>
        <div className="relative">
          <div className="absolute inset-0 flex items-center"><div className="w-full border-t border-gray-300" /></div>
          <div className="relative flex justify-center text-sm"><span className="bg-white px-2 text-gray-500">Or continue with</span></div>
        </div>
        <button onClick={handleGoogleSignIn} disabled={isSubmitting} className="flex w-full items-center justify-center gap-3 rounded-md border border-gray-300 bg-white px-4 py-3 text-gray-700" type="button">
          <svg className="h-5 w-5" viewBox="0 0 24 24" aria-hidden="true"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" /><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" /><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" /><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" /></svg>
          {isSubmitting ? 'Signing in...' : 'Continue with Google'}
        </button>
        <p className="text-center text-sm text-gray-600">Don&#39;t have an account? <Link href="/register" className="text-blue-600 hover:underline">Sign up</Link></p>
      </div>
    </main>
  );
}