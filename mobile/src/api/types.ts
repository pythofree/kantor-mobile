// Typy zgodne z api/openapi.yaml (kwoty i kursy jako tekst).

export type Tokens = { access: string; refresh: string };
export type User = { id: string; email: string };

export type Rate = { code: string; currency: string; bid: string; ask: string };
export type RateTable = {
  tableNo: string;
  effectiveDate: string;
  fetchedAt: string;
  sourceStale: boolean;
  rates: Rate[];
};
export type RateHistory = { code: string; points: { effectiveDate: string; mid: string }[] };

export type Balance = { currency: string; amount: string; version: number };
export type Wallet = { balances: Balance[]; serverTime: string };

export type Side = 'BUY' | 'SELL';
export type TradeRequest = { side: Side; currency: string; amount: string; rateTableNo: string };

export type Transaction = {
  id: string;
  type: 'BUY' | 'SELL' | 'DEPOSIT';
  sourceCurrency: string;
  targetCurrency: string;
  sourceAmount: string;
  targetAmount: string;
  rate: string;
  rateTableNo: string | null;
  status: 'COMPLETED' | 'REJECTED';
  idempotencyKey: string;
  createdAt: string;
};
export type TransactionPage = { results: Transaction[]; next: string | null };
export type TradeResult = { transaction: Transaction; balances: Balance[] };
