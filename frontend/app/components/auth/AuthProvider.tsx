'use client';

import { useEffect } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { useUser } from '@/app/stores/user';
import { apiClient, authEvents } from '@/app/api/client';

/**
 * AuthProvider: Initialize user session and handle 401 events
 */
export default function AuthProvider({ children }: { children: React.ReactNode }) {
  const { setUser, logout } = useUser();
  const router = useRouter();
  const pathname = usePathname();

  // Load user session on mount
  useEffect(() => {
    const loadUser = async () => {
      try {
        const { user } = await apiClient.getCurrentUser();
        setUser(user);
      } catch (error) {
        // Not logged in or session expired
        setUser(null);
      }
    };

    loadUser();
  }, [setUser]);

  // Listen for 401 events
  useEffect(() => {
    const handle401 = () => {
      logout();

      // Don't redirect if already on login or register page
      if (pathname !== '/login' && pathname !== '/register') {
        // Store the current path to redirect back after login
        sessionStorage.setItem('redirectAfterLogin', pathname);
        router.push('/login');
      }
    };

    authEvents.on401(handle401);

    return () => {
      authEvents.removeListener(handle401);
    };
  }, [logout, router, pathname]);

  return <>{children}</>;
}
