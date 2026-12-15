import Constants from 'expo-constants';

/**
 * Adres API. Kolejność:
 * 1. EXPO_PUBLIC_API_URL z pliku mobile/.env (np. serwer na innym komputerze),
 * 2. w trybie deweloperskim: ten sam komputer, na którym działa `expo start`
 *    (hostUri = "192.168.1.12:8081" → http://192.168.1.12:8000/api/v1) — działa w emulatorze i na telefonie w tej samej sieci Wi-Fi.
 */
function devServerApiUrl(): string {
  const host = Constants.expoConfig?.hostUri?.split(':')[0];
  return `http://${host ?? 'localhost'}:8000/api/v1`;
}

export const API_URL = process.env.EXPO_PUBLIC_API_URL || devServerApiUrl();

// NFR-03: odczyt 10 s, zapis 15 s
export const READ_TIMEOUT_MS = 10_000;
export const WRITE_TIMEOUT_MS = 15_000;

// NFR-04: do 3 ponowień odczytu z odstępem 1 s, 2 s, 4 s + losowy jitter
export const READ_RETRY_DELAYS_MS = [1000, 2000, 4000];
