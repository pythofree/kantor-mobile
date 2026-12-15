import * as Crypto from 'expo-crypto';
import { useCallback, useRef, useState } from 'react';

import { ApiError, NetworkError, type ApiResponse } from '@/api/client';
import { walletApi } from '@/api/endpoints';
import type { TradeResult } from '@/api/types';

/**
 * Stan operacji zmieniającej saldo (docs/diagrams/stany-operacji.mmd):
 * DRAFT → SENDING → CONFIRMED | REJECTED | UNKNOWN;  UNKNOWN → CHECKING → CONFIRMED | SENDING | UNKNOWN
 */
export type OperationState =
  | { status: 'DRAFT' }
  | { status: 'SENDING'; key: string }
  | { status: 'CONFIRMED'; key: string; result: TradeResult; replayed: boolean }
  | { status: 'REJECTED'; key: string; error: ApiError }
  | { status: 'UNKNOWN'; key: string; reason: string }
  | { status: 'CHECKING'; key: string };

/** Wysłanie żądania z podanym kluczem. Treść żądania jest zamknięta w funkcji w chwili potwierdzenia. */
type Send = (key: string) => Promise<ApiResponse<TradeResult>>;

/** Czy odpowiedź serwera jest ostatecznym odrzuceniem (nic się nie zmieniło)? */
function isFinalRejection(e: ApiError): boolean {
  if (e.code === 'IN_PROGRESS') return false; // to samo żądanie wciąż się wykonuje
  if (e.code === 'RATE_STALE') return true; // 503, ale serwer jasno mówi: transakcja niewykonana
  return e.status < 500; // 4xx = wynik znany; 5xx bez kodu = mogło się wykonać albo nie
}

export function useOperation() {
  const [state, setState] = useState<OperationState>({ status: 'DRAFT' });
  // Ref, a nie state: blokada musi zadziałać od razu, także przy podwójnym kliknięciu (S12)
  const inFlight = useRef(false);
  const pending = useRef<{ key: string; send: Send } | null>(null);

  const run = useCallback(async (key: string, send: Send) => {
    setState({ status: 'SENDING', key });
    try {
      const response = await send(key);
      setState({ status: 'CONFIRMED', key, result: response.data, replayed: response.replayed });
    } catch (e) {
      if (e instanceof ApiError && isFinalRejection(e)) {
        setState({ status: 'REJECTED', key, error: e });
      } else {
        // NFR-02: brak odpowiedzi ≠ porażka. Nie pokazujemy ani sukcesu, ani błędu.
        const reason = e instanceof NetworkError || e instanceof ApiError ? e.message : 'Nieznany błąd';
        setState({ status: 'UNKNOWN', key, reason });
      }
    }
  }, []);

  /** Nowa intencja użytkownika = nowy Idempotency-Key (generowany raz, przed wysłaniem). */
  const submit = useCallback(async (send: Send) => {
    if (inFlight.current) return;
    inFlight.current = true;
    const key = Crypto.randomUUID();
    pending.current = { key, send };
    try {
      await run(key, send);
    } finally {
      inFlight.current = false;
    }
  }, [run]);

  /** Rozstrzygnięcie UNKNOWN: pytamy serwer o wynik operacji o tym kluczu. */
  const check = useCallback(async () => {
    const op = pending.current;
    if (!op || inFlight.current) return;
    inFlight.current = true;
    setState({ status: 'CHECKING', key: op.key });
    try {
      const result = await walletApi.byKey(op.key);
      setState({ status: 'CONFIRMED', key: op.key, result, replayed: true });
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        // Serwer nie zna operacji → ponawiamy TO SAMO żądanie z TYM SAMYM kluczem
        await run(op.key, op.send);
      } else {
        const reason = e instanceof Error ? e.message : 'Nieznany błąd';
        setState({ status: 'UNKNOWN', key: op.key, reason });
      }
    } finally {
      inFlight.current = false;
    }
  }, [run]);

  const reset = useCallback(() => {
    pending.current = null;
    setState({ status: 'DRAFT' });
  }, []);

  return { state, submit, check, reset };
}
