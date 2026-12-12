# Backend: usługa Django REST

Implementacja kontraktu [`api/openapi.yaml`](../api/openapi.yaml). Stos: Python 3.12, Django 5.2, DRF, SimpleJWT,
PostgreSQL 16.

## Uruchomienie (środowisko deweloperskie)

```bash
# 1. Konfiguracja (z katalogu głównego repozytorium): uzupełnij hasło i DJANGO_SECRET_KEY
cp .env.example .env

# 2. Baza danych PostgreSQL 16 w Dockerze (port 5433 na hoście)
docker compose up -d --wait

# 3. Środowisko Pythona
cd backend
uv venv --python 3.12 .venv          # albo: python3.12 -m venv .venv
uv pip install --python .venv -r requirements.txt

# 4. Migracje i serwer
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 0.0.0.0:8000   # API: http://localhost:8000/api/v1/
```

Emulator Androida widzi komputer pod adresem `10.0.2.2` (jest w `DJANGO_ALLOWED_HOSTS` w `.env.example`).

## Testy

```bash
cd backend && .venv/bin/pytest
```

Testy wymagają działającej bazy z `docker compose` (pytest-django tworzy osobną bazę `test_kantor`).
API NBP jest w testach zastąpione atrapą (`tests/conftest.py::FakeNbp`), więc testy nie korzystają z internetu.
Testy równoległe (`tests/test_concurrency.py`) uruchamiają wiele wątków z osobnymi połączeniami DB,
dzięki czemu sprawdzają prawdziwe blokady PostgreSQL.

| Plik | Co sprawdza |
|---|---|
| `test_auth.py` | FR-01, FR-02: rejestracja, logowanie, refresh, 401, format błędów |
| `test_rates.py` | FR-04, FR-05, NFR-07: tabela C, kopia ≤ 15 min, NBP niedostępne (S14), archiwum z tabeli A |
| `test_wallet.py` | FR-03, FR-06: zasilenie, limity 1–100 000, idempotencja, izolacja użytkowników |
| `test_transactions.py` | FR-07–FR-10: kupno/sprzedaż, zaokrąglenia, S04, S13, S14, S16, historia, `by-key` |
| `test_concurrency.py` | NFR-06, S11, S12: 20 równoległych zakupów, równoległe ponowienia z tym samym kluczem, `409 IN_PROGRESS` |

## Zadania okresowe

```bash
.venv/bin/python manage.py refresh_rates            # pobranie tabeli C z NBP (np. cron co 15 min)
.venv/bin/python manage.py purge_idempotency_keys   # usunięcie kluczy starszych niż 24 h
```

Bez crona kurs też jest aktualny: `GET /rates` i `POST /transactions` odświeżają kopię, gdy jest starsza niż
`RATE_MAX_AGE_SECONDS` (900 s).

## Struktura

```
backend/
├── config/         # ustawienia (z .env), routing /api/v1/
├── core/           # errors.py: format {code, message, details}; money.py: Decimal + ROUND_HALF_UP
├── accounts/       # User (UUID, logowanie e-mailem), POST /auth/register
├── rates/          # nbp_client.py (jedyny kontakt z NBP), services.py (kopia tabel, świeżość), GET /rates…
├── wallet/         # Wallet, Balance, Transaction, IdempotencyKey
│   ├── services.py     # deposit(), trade(): blokady SELECT … FOR UPDATE, salda
│   ├── idempotency.py  # Idempotency-Key: replay, 422 REUSED, 409 IN_PROGRESS
│   └── views.py        # /wallet, /wallet/deposits, /transactions, /transactions/by-key/{key}
└── tests/
```

## Jak działa operacja zmieniająca saldo

1. Walidacja nagłówka `Idempotency-Key` (brak → `400`) i treści (`422`).
2. Klucz już zakończony → zapisana odpowiedź, `200` + `Idempotent-Replayed: true` (także gdy kurs się zmienił
   albo NBP nie działa); inna treść → `422 IDEMPOTENCY_KEY_REUSED`.
3. (tylko kupno/sprzedaż) Kurs z kopii tabeli C, pobierany **przed** otwarciem transakcji DB.
4. Jedna transakcja DB: `INSERT` klucza (UNIQUE) → blokada portfela `SELECT … FOR UPDATE` → kontrola salda →
   zmiana sald (`version + 1`) → zapis transakcji → zapis odpowiedzi przy kluczu → `COMMIT`.
5. Błąd w kroku 4 (np. `INSUFFICIENT_FUNDS`, `RATE_CHANGED`) wycofuje wszystko, łącznie z kluczem.

Równoległe żądanie z tym samym kluczem czeka na `INSERT` klucza najwyżej `IDEMPOTENCY_LOCK_TIMEOUT_MS` (3 s),
potem dostaje `409 IN_PROGRESS` z `Retry-After: 1`.

## Odstępstwa od ERD (M1)

- `balances`, `idempotency_keys`, `rates`: zamiast złożonego klucza głównego mają techniczny `id`
  oraz ograniczenie `UNIQUE` na (`wallet_id`, `currency`), (`user_id`, `key`), (`table_no`, `code`).
  Działa to tak samo, a Django obsługuje to w pełni (np. w panelu admina).
- `GET /transactions/by-key/{key}` w trakcie przetwarzania zwraca `404` (niezatwierdzony klucz jest niewidoczny
  dla innych transakcji). Klient ponawia wtedy `POST` z tym samym kluczem i dostaje `409 IN_PROGRESS` albo wynik.
- Dzień roboczy NBP liczony bez świąt (tylko pn–pt).
