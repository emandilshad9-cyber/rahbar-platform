'use client';

import { useState, useEffect } from 'react';
import { AuthProvider } from '@/contexts/AuthContext';

export function Providers({ children }: { children: React.ReactNode }) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  // Prevent rendering on server to avoid hydration issues with Firebase
  if (!mounted) {
    return null;
  }

  return <AuthProvider>{children}</AuthProvider>;
}