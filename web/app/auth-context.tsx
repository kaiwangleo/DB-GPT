import { getCurrentUser, logout as logoutRequest, unwrapAuthResponse } from '@/client/api/auth';
import { AuthUser } from '@/types/userinfo';
import { STORAGE_USERINFO_KEY, STORAGE_USERINFO_VALID_TIME_KEY } from '@/utils/constants/index';
import { useRouter } from 'next/router';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

type AuthContextValue = {
  user: AuthUser | null;
  loading: boolean;
  refreshUser: (options?: { preserveExisting?: boolean }) => Promise<AuthUser | null>;
  establishSession: (value: AuthUser) => void;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function isAuthOptionalPath(pathname: string) {
  return (
    pathname === '/login' ||
    pathname === '/change-password' ||
    pathname === '/access-denied' ||
    pathname.startsWith('/share')
  );
}

function getResponseStatus(error: unknown): number | undefined {
  if (typeof error !== 'object' || error === null || !('response' in error)) return undefined;
  const response = (error as { response?: { status?: number } }).response;
  return response?.status;
}

function persistUserCache(user: AuthUser) {
  if (typeof window === 'undefined') return;
  try {
    // This cache is only used by legacy display components. It is never read for
    // authentication or authorization decisions, and storage failures must not
    // turn a successful server response into a failed login.
    window.localStorage.setItem(STORAGE_USERINFO_KEY, JSON.stringify(user));
    window.localStorage.setItem(STORAGE_USERINFO_VALID_TIME_KEY, Date.now().toString());
  } catch {
    // Private browsing/quota restrictions are harmless for the auth state.
  }
}

function clearUserCache() {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(STORAGE_USERINFO_KEY);
    window.localStorage.removeItem(STORAGE_USERINFO_VALID_TIME_KEY);
  } catch {
    // Ignore storage restrictions while clearing local display data.
  }
}

function normalizeUser(value: unknown): AuthUser {
  if (!value || typeof value !== 'object') throw new Error('Invalid user response');
  const currentUser = value as AuthUser;
  return {
    ...currentUser,
    user_id: currentUser.user_id || currentUser.id,
    user_no: currentUser.user_no || currentUser.id,
    user_channel: currentUser.user_channel || 'local_email',
    nick_name: currentUser.nick_name || currentUser.display_name,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const userRef = useRef<AuthUser | null>(null);
  const requestRef = useRef<Promise<AuthUser | null> | null>(null);
  const requestIdRef = useRef(0);
  const authEpochRef = useRef(0);
  const mountedRef = useRef(true);

  const applyUser = useCallback((nextUser: AuthUser | null) => {
    userRef.current = nextUser;
    if (mountedRef.current) setUser(nextUser);
    if (nextUser) persistUserCache(nextUser);
    else clearUserCache();
  }, []);

  const establishSession = useCallback(
    (value: AuthUser) => {
      // The login endpoint has already authenticated this user. Publish that
      // server response before the route transition so the protected-route guard
      // never observes a transient null state. The next full-page load validates
      // the session cookie through /auth/me; no competing probe is started here.
      const normalizedUser = normalizeUser(value);
      authEpochRef.current += 1;
      requestIdRef.current += 1;
      requestRef.current = null;
      applyUser(normalizedUser);
      if (mountedRef.current) setLoading(false);
    },
    [applyUser],
  );

  const refreshUser = useCallback(
    async (options?: { preserveExisting?: boolean }) => {
      // Route transitions can cause the provider effect and the login form to ask
      // for /auth/me at nearly the same time. Reuse the same request so an older
      // response cannot overwrite a newer authentication state.
      if (requestRef.current) return requestRef.current;

      const requestId = ++requestIdRef.current;
      const authEpoch = authEpochRef.current;
      if (mountedRef.current) setLoading(true);
      const previousUser = userRef.current;
      const preserveExisting = options?.preserveExisting ?? false;
      const request = (async () => {
        try {
          const response = await getCurrentUser();
          const normalizedUser = normalizeUser(unwrapAuthResponse<AuthUser>(response));
          if (authEpoch !== authEpochRef.current) return userRef.current;
          // Keep the server response as the source of truth while exposing the
          // legacy identifiers that older chat pages still read from the display
          // cache. These fallbacks are only for request/display compatibility and
          // are never used for authorization decisions.
          applyUser(normalizedUser);
          return normalizedUser;
        } catch (error) {
          if (authEpoch !== authEpochRef.current) return userRef.current;
          // A transient network/CORS failure during a route transition should not
          // erase an already established session. A confirmed 401 still clears it.
          if (!previousUser || (getResponseStatus(error) === 401 && !preserveExisting)) {
            applyUser(null);
            return null;
          }
          return previousUser;
        } finally {
          if (requestId === requestIdRef.current) {
            requestRef.current = null;
            if (mountedRef.current) setLoading(false);
          }
        }
      })();
      requestRef.current = request;
      return request;
    },
    [applyUser],
  );

  const signOut = useCallback(async () => {
    authEpochRef.current += 1;
    requestIdRef.current += 1;
    requestRef.current = null;
    applyUser(null);
    setLoading(false);
    try {
      await logoutRequest();
    } catch {
      // The local state must be cleared even when the server session expired.
    }
  }, [applyUser]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!router.isReady) return;
    if (isAuthOptionalPath(router.pathname)) {
      if (!userRef.current) setLoading(false);
      return;
    }
    // A successful login already validated the session immediately before the
    // route change. Avoid a second /auth/me request during that transition.
    if (userRef.current) {
      setLoading(false);
      return;
    }
    void refreshUser();
  }, [refreshUser, router.isReady, router.pathname]);

  const value = useMemo(
    () => ({ user, loading, refreshUser, establishSession, signOut }),
    [establishSession, loading, refreshUser, signOut, user],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used within AuthProvider');
  return value;
}
