import { tokenStore } from '@/auth/tokenStore';
import { API_URL, READ_RETRY_DELAYS_MS, READ_TIMEOUT_MS, WRITE_TIMEOUT_MS } from '@/lib/config';

import type { Tokens } from './types';

/** Serwer odpowiedział błędem w formacie {code, message, details} — wynik jest znany. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: Record<string, unknown> = {},
    public retryAfterSec: number | null = null,
  ) {
    super(message);
  }
}

/** Brak odpowiedzi serwera (brak sieci lub timeout) — przy zapisie wynik jest NIEZNANY. */
export class NetworkError extends Error {
  constructor(public reason: 'timeout' | 'network') {
    super(reason === 'timeout' ? 'Serwer nie odpowiedział w wymaganym czasie' : 'Brak połączenia z serwerem');
  }
}

export type ApiResponse<T> = { status: number; data: T; replayed: boolean };

type Method = 'GET' | 'POST';
type RawResponse = { status: number; headers: Headers; body: any };

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Jedno żądanie HTTP z timeoutem obejmującym także odczyt treści odpowiedzi. */
async function fetchWithTimeout(url: string, init: RequestInit, timeoutMs: number): Promise<RawResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, { ...init, signal: controller.signal });
    const text = await response.text();
    let body: any = null;
    try {
      body = text ? JSON.parse(text) : null;
    } catch {
      body = null; // np. strona HTML z błędem proxy
    }
    return { status: response.status, headers: response.headers, body };
  } catch {
    throw new NetworkError(controller.signal.aborted ? 'timeout' : 'network');
  } finally {
    clearTimeout(timer);
  }
}

function toResult<T>(raw: RawResponse): ApiResponse<T> {
  if (raw.status >= 200 && raw.status < 300) {
    return { status: raw.status, data: raw.body as T, replayed: raw.headers.get('Idempotent-Replayed') === 'true' };
  }
  const retryAfter = Number(raw.headers.get('Retry-After'));
  if (raw.body && typeof raw.body.code === 'string') {
    throw new ApiError(raw.status, raw.body.code, raw.body.message ?? '', raw.body.details ?? {},
      Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : null);
  }
  // Odpowiedź bez naszego formatu (np. 502 z proxy) — kod INTERNAL
  throw new ApiError(raw.status, 'INTERNAL', `Błąd serwera (HTTP ${raw.status})`);
}

class ApiClient {
  private refreshing: Promise<boolean> | null = null;

  constructor(private baseUrl: string) {}

  private async send(method: Method, path: string, body: unknown, headers: Record<string, string>,
                     timeoutMs: number, auth: boolean): Promise<RawResponse> {
    const attempt = () => {
      const access = auth ? tokenStore.getAccess() : null;
      return fetchWithTimeout(this.baseUrl + path, {
        method,
        headers: {
          Accept: 'application/json',
          ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
          ...(access ? { Authorization: `Bearer ${access}` } : {}),
          ...headers,
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
      }, timeoutMs);
    };

    const raw = await attempt();
    // S15: token wygasł → odświeżamy i ponawiamy TO SAMO żądanie (z tym samym Idempotency-Key)
    if (raw.status === 401 && auth && tokenStore.getRefresh()) {
      if (await this.refreshTokens()) return attempt();
      await tokenStore.clear(); // refresh też nieważny → wylogowanie
    }
    return raw;
  }

  /** Jedno odświeżenie naraz, nawet gdy kilka żądań dostanie 401 jednocześnie. */
  private refreshTokens(): Promise<boolean> {
    if (!this.refreshing) {
      this.refreshing = (async () => {
        try {
          const raw = await fetchWithTimeout(this.baseUrl + '/auth/refresh', {
            method: 'POST',
            headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh: tokenStore.getRefresh() }),
          }, READ_TIMEOUT_MS);
          if (raw.status !== 200) return false;
          await tokenStore.save(raw.body as Tokens);
          return true;
        } catch {
          return false; // brak sieci — nie wylogowujemy, żądanie zwróci 401 i spróbujemy później
        } finally {
          this.refreshing = null;
        }
      })();
    }
    return this.refreshing;
  }

  /**
   * Odczyt (bezpieczny do powtórzenia): timeout 10 s i do 3 ponowień przy braku sieci,
   * timeoucie lub błędzie 5xx. Błędy 4xx nie są ponawiane — powtórzenie nic by nie zmieniło.
   */
  async get<T>(path: string, auth = true): Promise<T> {
    for (let attempt = 0; ; attempt++) {
      try {
        return toResult<T>(await this.send('GET', path, undefined, {}, READ_TIMEOUT_MS, auth)).data;
      } catch (e) {
        const retryable = e instanceof NetworkError || (e instanceof ApiError && e.status >= 500);
        if (!retryable || attempt >= READ_RETRY_DELAYS_MS.length) throw e;
        const jitter = Math.random() * 300;
        console.log(`[ApiClient] GET ${path} — próba ${attempt + 1} nieudana, ponowienie za ${READ_RETRY_DELAYS_MS[attempt]} ms`);
        await sleep(READ_RETRY_DELAYS_MS[attempt] + jitter);
      }
    }
  }

  /**
   * Zapis: timeout 15 s, BEZ automatycznego ponawiania. Operacje zmieniające saldo dostają
   * Idempotency-Key — ponowić je może tylko TradeService, zawsze z tym samym kluczem.
   */
  async post<T>(path: string, body: unknown, idempotencyKey?: string, auth = true): Promise<ApiResponse<T>> {
    const headers: Record<string, string> = idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {};
    return toResult<T>(await this.send('POST', path, body, headers, WRITE_TIMEOUT_MS, auth));
  }
}

export const apiClient = new ApiClient(API_URL);
