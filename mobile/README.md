# Mobile: aplikacja React Native (Expo)

Expo SDK 58, React Native 0.88, TypeScript, Expo Router. Działa w **Expo Go** (bez własnego buildu natywnego).

## Uruchomienie

```bash
# 1. Backend musi nasłuchiwać na wszystkich interfejsach (patrz backend/README.md):
cd backend && .venv/bin/python manage.py runserver 0.0.0.0:8000
#    adres IP komputera dopisz do DJANGO_ALLOWED_HOSTS w .env

# 2. Aplikacja
cd mobile
npm install
npx expo start            # potem: "a" = emulator Androida, albo zeskanuj kod QR w Expo Go na telefonie
```

Adres API: domyślnie `http://<komputer, na którym działa expo start>:8000/api/v1` (to działa w emulatorze i na
telefonie w tej samej sieci Wi-Fi). Inny port lub serwer: `cp .env.example .env` i ustaw `EXPO_PUBLIC_API_URL`.
Aktualny adres jest wyświetlany na dole ekranu logowania.

## Sprawdzanie

```bash
npm run typecheck   # tsc --noEmit
npm test            # testy jednostkowe arytmetyki pieniężnej (wbudowany test runner Node.js)
```

## Struktura

```
src/
├── app/                    # ekrany (Expo Router: każdy plik = ekran)
│   ├── _layout.tsx         # AuthProvider + Stack.Protected (bez sesji → logowanie)
│   ├── (auth)/             # login, register
│   ├── (tabs)/             # index = Kursy, wallet = Portfel, history = Historia
│   ├── rate/[code].tsx     # wykres i notowania kursu średniego (tabela A)
│   ├── trade.tsx           # kupno / sprzedaż
│   └── deposit.tsx         # zasilenie konta
├── api/
│   ├── client.ts           # ApiClient: timeouty 10/15 s, retry odczytów 1/2/4 s + jitter, refresh JWT
│   ├── endpoints.ts        # funkcje dla każdego endpointu z api/openapi.yaml
│   └── types.ts
├── auth/                   # tokenStore (SecureStore), AuthContext
├── trade/useOperation.ts   # stany operacji DRAFT → SENDING → CONFIRMED | REJECTED | UNKNOWN, Idempotency-Key
├── components/             # UI, wykres (react-native-svg), panel statusu operacji
└── lib/                    # money.ts (BigInt, bez float), formatowanie, useAsync, konfiguracja
```

## Zasady zaimplementowane w M2

- Sukces operacji jest pokazywany **tylko** po odpowiedzi 2xx serwera (NFR-02).
- Jeden `Idempotency-Key` (UUID v4, `expo-crypto`) na jedno naciśnięcie „Potwierdź”; przycisk jest blokowany
  od razu (ref, nie state), więc podwójne kliknięcie nie wysyła dwóch żądań (S12).
- Brak odpowiedzi / timeout / 5xx przy zapisie → stan `UNKNOWN`, przycisk „Sprawdź status” →
  `GET /transactions/by-key/{key}`: `200` → potwierdzone, `404` → ponowienie **z tym samym kluczem**.
- `409 RATE_CHANGED` → aplikacja pobiera nową tabelę i prosi o ponowne potwierdzenie (nowa intencja = nowy klucz, S16).
- Wycena w aplikacji jest liczona na BigInt z `ROUND_HALF_UP`, tak jak na serwerze, ale to tylko podgląd.

## Do zrobienia w tygodniu 3 (odporność sieciowa)

- cache SQLite z czasem aktualizacji (kursy, salda, historia) i etykieta „offline”,
- `NetworkMonitor` (NetInfo): blokada operacji offline,
- trwały `PendingOperationStore`: operacja `UNKNOWN` przetrwa zamknięcie ekranu i aplikacji,
- `SyncManager`: automatyczne rozstrzyganie `UNKNOWN` po powrocie sieci.
