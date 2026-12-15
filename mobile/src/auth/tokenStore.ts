import * as SecureStore from 'expo-secure-store';

import type { Tokens } from '@/api/types';

/**
 * Tokeny JWT: w pamięci (szybki dostęp przy każdym żądaniu) + w SecureStore
 * (Keychain / Android Keystore — zaszyfrowane, przetrwają restart aplikacji).
 */
const ACCESS = 'kantor.access';
const REFRESH = 'kantor.refresh';

let tokens: Tokens | null = null;
const listeners = new Set<(signedIn: boolean) => void>();

function notify() {
  listeners.forEach((fn) => fn(tokens !== null));
}

export const tokenStore = {
  async load(): Promise<boolean> {
    const [access, refresh] = await Promise.all([SecureStore.getItemAsync(ACCESS), SecureStore.getItemAsync(REFRESH)]);
    tokens = access && refresh ? { access, refresh } : null;
    return tokens !== null;
  },

  getAccess: () => tokens?.access ?? null,
  getRefresh: () => tokens?.refresh ?? null,

  async save(next: Tokens) {
    tokens = next;
    await Promise.all([SecureStore.setItemAsync(ACCESS, next.access), SecureStore.setItemAsync(REFRESH, next.refresh)]);
    notify();
  },

  async clear() {
    tokens = null;
    await Promise.all([SecureStore.deleteItemAsync(ACCESS), SecureStore.deleteItemAsync(REFRESH)]);
    notify();
  },

  /** AuthContext nasłuchuje zmian: np. nieudany refresh → wylogowanie → ekran logowania. */
  subscribe(fn: (signedIn: boolean) => void) {
    listeners.add(fn);
    return () => {
      listeners.delete(fn);
    };
  },
};
