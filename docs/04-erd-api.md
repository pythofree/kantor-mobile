# Lab 04 — ERD, kontrakt API i M1: Analiza i projekt

## 1. Model danych (ERD)

![ERD](diagrams/erd.png)

| Tabela | Klucz główny | Klucze obce | Najważniejsze ograniczenia |
|---|---|---|---|
| `users` | `id` (UUID) | — | `email` UNIQUE, hasło jako hash (Argon2/PBKDF2) |
| `wallets` | `id` (UUID) | `user_id → users.id` | `user_id` UNIQUE (1 portfel na użytkownika) |
| `balances` | (`wallet_id`, `currency`) | `wallet_id → wallets.id` | `amount NUMERIC(18,2) CHECK (amount >= 0)`; `version` — znacznik wersji (*version stamp*) zwiększany przy każdej zmianie |
| `transactions` | `id` (UUID) | `user_id → users.id`, `rate_table_no → rate_tables.table_no` | `type IN ('BUY','SELL','DEPOSIT')`; `source_currency`, `target_currency`; `source_amount`, `target_amount > 0`; `rate` zapisany na stałe (zmiana kursów NBP nie zmienia historii); `created_at`; UNIQUE (`user_id`, `idempotency_key`) |
| `idempotency_keys` | (`user_id`, `key`) | `user_id → users.id`, `transaction_id → transactions.id` | `payload_hash` SHA-256; ważność 24 h |
| `rate_tables` | `table_no` | — | `table_type IN ('A','C')`, `effective_date` |
| `rates` | (`table_no`, `code`) | `table_no → rate_tables.table_no` | `bid`, `ask` dla tabeli C; `mid` dla tabeli A |

Typy pieniężne: `NUMERIC` (nigdy `float`) — kwoty 2 miejsca po przecinku, kursy 4 miejsca (jak w NBP).
Zaokrąglenie kwoty PLN: `ROUND_HALF_UP` do 0,01.

## 2. Sposób wykorzystania kursów NBP

| Operacja | Kurs | Źródło | Przeliczenie |
|---|---|---|---|
| Kupno (PLN → waluta) | sprzedaży `ask` | NBP tabela C | koszt PLN = kwota × ask, zaokr. 0,01 |
| Sprzedaż (waluta → PLN) | kupna `bid` | NBP tabela C | wpływ PLN = kwota × bid, zaokr. 0,01 |
| Podgląd kursów aktualnych/archiwalnych | `mid`, `bid`/`ask` | NBP tabela A i C | prezentacja |
| Zasilenie konta | — | symulowany przelew | PLN, kurs 1,0000 |

Zastosowany kurs, numer tabeli NBP, waluty, kwoty oraz data i czas są zapisywane razem z transakcją —
późniejsza zmiana kursów nie zmienia danych historycznych. Saldo ustala wyłącznie serwer.

## 2a. Kontrakt REST API (skrót)

Pełny kontrakt: [`api/openapi.yaml`](../api/openapi.yaml). Bazowy URL: `https://<host>/api/v1`. Format JSON, UTF-8.
Uwierzytelnianie: nagłówek `Authorization: Bearer <access JWT>` (ważność 15 min, refresh 7 dni).

| Metoda | Ścieżka | Typ | Opis | Kody |
|---|---|---|---|---|
| POST | `/auth/register` | zapis | rejestracja + pusty portfel | 201, 409, 422 |
| POST | `/auth/login` | — | logowanie, zwraca `access`, `refresh` | 200, 401 |
| POST | `/auth/refresh` | — | nowy token dostępu | 200, 401 |
| GET | `/rates` | odczyt | aktualna tabela C (bid/ask) | 200, 503 |
| GET | `/rates/{code}/history?days=30` | odczyt | historia kursu (tabela A, mid) | 200, 404 |
| GET | `/wallet` | odczyt | salda użytkownika | 200, 401 |
| POST | `/wallet/deposits` | **zapis** | zasilenie konta symulowanym przelewem, **wymaga `Idempotency-Key`** | 201, 200 (replay), 422 |
| POST | `/transactions` | **zapis** | kupno / sprzedaż, **wymaga `Idempotency-Key`** | 201, 200 (replay), 409, 422, 503 |
| GET | `/transactions?page=1` | odczyt | historia transakcji | 200, 401 |
| GET | `/transactions/by-key/{key}` | odczyt | wynik operacji po kluczu idempotencji | 200, 404 |

### Przykład — odczyt kursów

```http
GET /api/v1/rates
Authorization: Bearer eyJ...
```
```json
{
  "tableNo": "238/C/NBP/2026",
  "effectiveDate": "2026-12-09",
  "fetchedAt": "2026-12-09T08:20:11Z",
  "sourceStale": false,
  "rates": [
    { "code": "EUR", "currency": "euro", "bid": 4.2266, "ask": 4.3120 },
    { "code": "USD", "currency": "dolar amerykański", "bid": 3.5941, "ask": 3.6667 }
  ]
}
```

### Przykład — kupno waluty

```http
POST /api/v1/transactions
Authorization: Bearer eyJ...
Idempotency-Key: 7f3c2a9e-1b4d-4e8a-9c61-2d0f5e7a8b10
Content-Type: application/json

{ "side": "BUY", "currency": "EUR", "amount": "100.00", "rateTableNo": "238/C/NBP/2026" }
```
Odpowiedź przy pierwszym wykonaniu — `201 Created`:
```json
{
  "transaction": {
    "id": "c1e5...", "type": "BUY",
    "sourceCurrency": "PLN", "targetCurrency": "EUR", "sourceAmount": "431.20", "targetAmount": "100.00",
    "rate": "4.3120", "rateTableNo": "238/C/NBP/2026",
    "status": "COMPLETED", "createdAt": "2026-12-09T19:14:03Z"
  },
  "balances": [ { "currency": "PLN", "amount": "9568.80" }, { "currency": "EUR", "amount": "100.00" } ]
}
```
Powtórzenie z tym samym kluczem i tą samą treścią — `200 OK`, nagłówek `Idempotent-Replayed: true`, **identyczne ciało**.

### Format błędów

```json
{ "code": "INSUFFICIENT_FUNDS", "message": "Niewystarczające saldo PLN", "details": { "required": "431.20", "available": "120.00" } }
```

| Kod HTTP | `code` | Znaczenie dla klienta |
|---|---|---|
| 400 | `IDEMPOTENCY_KEY_MISSING` | błąd programisty — brak nagłówka |
| 401 | `UNAUTHORIZED` | odśwież token / zaloguj ponownie |
| 409 | `RATE_CHANGED` | nowa tabela NBP — pokaż nową wycenę, nowa intencja = nowy klucz |
| 409 | `IN_PROGRESS` | to samo żądanie jest właśnie przetwarzane — odczekaj `Retry-After` |
| 422 | `INSUFFICIENT_FUNDS` | wynik ostateczny — odrzucone |
| 422 | `VALIDATION_ERROR` | wynik ostateczny — popraw dane |
| 422 | `IDEMPOTENCY_KEY_REUSED` | ten sam klucz z inną treścią — odrzucone |
| 503 | `RATE_STALE` | brak aktualnego kursu — transakcja niewykonana, spróbuj później |
| 5xx / brak odpowiedzi | — | **wynik nieznany** → `UNKNOWN`, rozstrzygnięcie przez `by-key` |

## 3. Ochrona przed podwójnym wykonaniem (stabilna tożsamość operacji)

1. Klient generuje **jeden** `Idempotency-Key` (UUID v4) na **jedną intencję użytkownika**
   (jedno naciśnięcie „Potwierdź”) i zapisuje go lokalnie **przed** wysłaniem.
2. Wszystkie ponowienia tej intencji używają tego samego klucza.
3. Serwer w transakcji DB:
   - wstawia rekord (`user_id`, `key`, `payload_hash`) — klucz główny gwarantuje unikalność także przy
     dwóch równoległych żądaniach (drugie czeka na blokadę lub dostaje `409 IN_PROGRESS`),
   - jeśli rekord już istnieje i `payload_hash` się zgadza → zwraca zapisaną odpowiedź,
   - jeśli `payload_hash` jest inny → `422 IDEMPOTENCY_KEY_REUSED`,
   - zmienia salda z blokadą `SELECT … FOR UPDATE` i zapisuje transakcję oraz odpowiedź w tym samym COMMIT.
4. Rekordy kluczy są usuwane po 24 h (zadanie okresowe); transakcja zachowuje klucz w kolumnie `idempotency_key`,
   więc `GET /transactions/by-key/{key}` działa także później.

## 4. Odzyskiwanie wyniku po utraconej odpowiedzi

| Sytuacja | Działanie klienta | Wynik |
|---|---|---|
| timeout / zerwane połączenie po wysłaniu | status `UNKNOWN`, blokada nowej operacji na tej samej walucie | — |
| sieć wróciła | `GET /transactions/by-key/{key}` | `200` → `CONFIRMED` |
| | | `404` → ponowienie `POST` z tym samym kluczem → `201` lub ostateczny `4xx` |
| | | `409 IN_PROGRESS` → odczekanie i ponowne sprawdzenie |
| po rozstrzygnięciu | `GET /wallet`, `GET /transactions` | stan serwera nadpisuje cache |

Odniesienie do wykładu „Mobilne bazy danych”: transakcje w środowisku mobilnym są **długotrwałe i podatne na błędy**
z powodu odłączeń, dlatego rolę **koordynatora** pełni serwer, a klient po odłączeniu porównuje stan za pomocą
**znacznika wersji** (`balances.version`) i odpytuje serwer o autorytatywny wynik.

## 5. Plan implementacji

| Etap | Lab / tydzień | Zakres | Milestone |
|---|---|---|---|
| 1 | 1–4 | analiza, wymagania, UML, ERD, kontrakt API | **M1** |
| 2 | 5 | Django + PostgreSQL: modele, migracje, `GET /rates`, `POST /transactions` (bez sieciowych zabezpieczeń) | |
| 3 | 6 | React Native: ekrany Kursy, Kupno/Sprzedaż, stany ładowania/sukcesu/błędu | |
| 4 | 7 | rejestracja, logowanie JWT, autoryzacja per użytkownik | |
| 5 | 8 | integracja NBP (tabela A i C), obsługa niedostępności NBP | **M2** |
| 6 | 9 | `transaction.atomic`, `select_for_update`, test równoległych zakupów | |
| 7 | 10 | timeouty, retry odczytów, `Idempotency-Key`, `by-key`, symulacja utraty odpowiedzi | |
| 8 | 11 | cache SQLite, etykiety świeżości, blokada operacji offline | |
| 9 | 12 | `SyncManager`, rozstrzyganie `UNKNOWN` po reconnect | |
| 10 | 13 | macierz testów S01–S16, dowody (logi, zrzuty, stan DB) | **M3** |
| 11 | 14–15 | testy akceptacyjne, instrukcje, raport końcowy, prezentacja | **M4** |

Narzędzia do symulacji awarii sieci (M3): tryb samolotowy / Network Link Conditioner (iOS), emulator Androida
(`Network: none / slow`), proxy z opóźnieniem i zrywaniem połączeń (np. Toxiproxy), middleware Django
symulujący `utratę odpowiedzi po COMMIT` (flaga środowiskowa tylko w trybie testowym).
