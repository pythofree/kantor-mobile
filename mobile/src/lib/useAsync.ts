import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';

export type AsyncState<T> = {
  data: T | null;
  error: unknown;
  loading: boolean;
  reload: () => Promise<void>;
};

/**
 * Ładuje dane przy każdym wejściu na ekran (focus) i udostępnia reload() (np. pull-to-refresh).
 * Poprzednie dane zostają widoczne podczas odświeżania.
 */
export function useAsync<T>(load: () => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const requestId = useRef(0);

  const reload = useCallback(async () => {
    const id = ++requestId.current;
    setLoading(true);
    try {
      const result = await load();
      if (id === requestId.current) {
        setData(result);
        setError(null);
      }
    } catch (e) {
      if (id === requestId.current) setError(e); // odpowiedź na starsze żądanie ignorujemy
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, deps);

  useFocusEffect(
    useCallback(() => {
      reload();
    }, [reload]),
  );

  return { data, error, loading, reload };
}
