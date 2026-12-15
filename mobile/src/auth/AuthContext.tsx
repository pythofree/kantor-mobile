import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { authApi } from '@/api/endpoints';

import { tokenStore } from './tokenStore';

type Status = 'loading' | 'signedOut' | 'signedIn';

type AuthValue = {
  status: Status;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>('loading');

  useEffect(() => {
    // Start aplikacji: czy w SecureStore są tokeny z poprzedniej sesji?
    tokenStore.load().then((signedIn) => setStatus(signedIn ? 'signedIn' : 'signedOut'));
    // Każda zmiana tokenów (logowanie, wylogowanie, nieudany refresh) przełącza nawigację
    return tokenStore.subscribe((signedIn) => setStatus(signedIn ? 'signedIn' : 'signedOut'));
  }, []);

  const value = useMemo<AuthValue>(() => ({
    status,
    login: async (email, password) => {
      await tokenStore.save(await authApi.login(email, password));
    },
    register: async (email, password) => {
      await authApi.register(email, password);
      await tokenStore.save(await authApi.login(email, password));
    },
    logout: () => tokenStore.clear(), // FR-11 (cache lokalny dojdzie w tygodniu 3)
  }), [status]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth poza AuthProvider');
  return value;
}
