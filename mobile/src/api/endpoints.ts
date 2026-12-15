import { apiClient } from './client';
import type {
  RateHistory,
  RateTable,
  Tokens,
  TradeRequest,
  TradeResult,
  TransactionPage,
  User,
  Wallet,
} from './types';

export const authApi = {
  register: (email: string, password: string) =>
    apiClient.post<User>('/auth/register', { email, password }, undefined, false),
  login: async (email: string, password: string) =>
    (await apiClient.post<Tokens>('/auth/login', { email, password }, undefined, false)).data,
};

export const ratesApi = {
  getRates: () => apiClient.get<RateTable>('/rates'),
  getHistory: (code: string, days: number) => apiClient.get<RateHistory>(`/rates/${code}/history?days=${days}`),
};

export const walletApi = {
  getWallet: () => apiClient.get<Wallet>('/wallet'),
  getTransactions: (page: number) => apiClient.get<TransactionPage>(`/transactions?page=${page}`),
  deposit: (amount: string, key: string) => apiClient.post<TradeResult>('/wallet/deposits', { amount }, key),
  trade: (request: TradeRequest, key: string) => apiClient.post<TradeResult>('/transactions', request, key),
  byKey: (key: string) => apiClient.get<TradeResult>(`/transactions/by-key/${key}`),
};
