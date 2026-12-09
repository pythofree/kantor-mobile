# Lab 02 — Wymagania i scenariusze sieciowe

## 1. Wymagania funkcjonalne

Każde wymaganie ma kryterium weryfikacji (test), które zostanie użyte w M3/M4.

| ID | Wymaganie | Kryterium weryfikacji |
|---|---|---|
| FR-01 | Użytkownik może się zarejestrować e-mailem i hasłem (min. 8 znaków). | `POST /auth/register` z poprawnymi danymi → `201`; ponownie ten sam e-mail → `409`. |
| FR-02 | Użytkownik może się zalogować i otrzymuje token dostępu i token odświeżania. | Poprawne dane → `200` z `access` i `refresh`; złe hasło → `401`. |
| FR-03 | Użytkownik zasila konto w PLN **symulowanym przelewem wirtualnym** (1–100 000 PLN na operację, z `Idempotency-Key`). Nowe konto ma saldo 0. | `POST /wallet/deposits` 500 PLN → saldo +500, transakcja `DEPOSIT` w historii; ponowienie z tym samym kluczem → bez zmian. |
| FR-04 | Użytkownik widzi aktualne kursy kupna/sprzedaży z NBP (tabela C) z datą publikacji. | `GET /rates` zwraca listę walut, `bid`, `ask`, `effectiveDate`; wartości zgodne z NBP dla tej daty. |
| FR-05 | Użytkownik widzi **kursy archiwalne** wybranej waluty (tabela A, do 93 dni wstecz) jako listę i wykres. | `GET /rates/EUR/history?days=30` zwraca notowania zgodne z NBP, posortowane po dacie. |
| FR-06 | Użytkownik widzi salda swojego portfela we wszystkich walutach. | `GET /wallet` zwraca salda wyłącznie zalogowanego użytkownika. |
| FR-07 | Użytkownik może kupić walutę za PLN po kursie sprzedaży NBP (`ask`). | Kupno 100 EUR: saldo EUR +100, saldo PLN − 100 × ask (zaokr. do 0,01). |
| FR-08 | Użytkownik może sprzedać walutę za PLN po kursie kupna NBP (`bid`). | Sprzedaż 50 EUR: saldo EUR −50, saldo PLN + 50 × bid. |
| FR-09 | System odrzuca operację przy niewystarczającym saldzie. | Kupno za kwotę > saldo PLN → `422 INSUFFICIENT_FUNDS`, salda bez zmian. |
| FR-10 | Użytkownik widzi historię swoich transakcji: rodzaj operacji, waluta źródłowa i docelowa, kwoty, zastosowany kurs, data i czas. | `GET /transactions` zwraca transakcje tylko tego użytkownika; zmiana kursów NBP nie zmienia zapisanych transakcji. |
| FR-11 | Użytkownik może się wylogować; aplikacja usuwa token i dane z cache. | Po wylogowaniu cache pusty, żądania bez tokenu → `401`. |

## 2. Wymagania niefunkcjonalne

| ID | Wymaganie | Kryterium weryfikacji |
|---|---|---|
| NFR-01 | **Idempotencja:** każda operacja kupna/sprzedaży ma `Idempotency-Key`; powtórzenie z tym samym kluczem nie zmienia stanu drugi raz. | Dwa identyczne `POST` z tym samym kluczem → jedna transakcja w DB, obie odpowiedzi z tym samym `transactionId`. |
| NFR-02 | **Brak fałszywego sukcesu:** aplikacja pokazuje sukces operacji tylko po odpowiedzi `2xx` serwera. | Test z utratą odpowiedzi: UI pokazuje stan „nieznany”, nie „sukces”. |
| NFR-03 | **Timeouty:** odczyt 10 s, zapis 15 s; po przekroczeniu UI pokazuje stan opóźnienia/niepewności. | Symulacja opóźnienia 20 s → komunikat po 15 s, brak zawieszenia UI. |
| NFR-04 | **Retry odczytów:** do 3 prób z wykładniczym odstępem (1 s, 2 s, 4 s) + losowy jitter. | Log klienta pokazuje 3 próby z rosnącymi odstępami. |
| NFR-05 | **Cache offline:** kursy, salda i historia dostępne bez sieci, także po restarcie aplikacji, z czasem aktualizacji. | Tryb samolotowy + restart → dane widoczne z etykietą „offline, aktualizacja: …”. |
| NFR-06 | **Spójność:** saldo nigdy nie jest ujemne; zmiana sald i zapis transakcji są atomowe. | Test 20 równoległych zakupów przekraczających saldo → suma zgodna, brak ujemnego salda. |
| NFR-07 | **Świeżość kursu:** serwer wycenia transakcję po własnej kopii tabeli C (odświeżanej co ≤ 15 min). Jeśli klient potwierdził inną tabelę niż aktualna na serwerze → `409 RATE_CHANGED` (użytkownik potwierdza nową wycenę). Jeśli kopia serwera jest starsza niż ostatni dzień roboczy, a NBP nie odpowiada → `503 RATE_STALE`. | Test ze zmianą numeru tabeli → `409`; test z wyłączonym NBP i starą kopią → `503`, salda bez zmian. |
| NFR-08 | **Bezpieczeństwo:** HTTPS, hasła hashowane (PBKDF2/Argon2), autoryzacja po stronie serwera, brak sekretów w Git. | Żądanie do cudzego zasobu → `403/404`; skan repozytorium bez sekretów. |
| NFR-09 | **Czytelne błędy:** każdy błąd API ma format `{code, message, details}`; aplikacja rozróżnia błąd walidacji (4xx) od braku sieci. | Test: brak sieci → „Brak połączenia”; `422` → komunikat walidacji. |
| NFR-10 | **Synchronizacja:** po odzyskaniu sieci aplikacja pobiera stan autorytatywny i rozstrzyga operacje `UNKNOWN` w ≤ 10 s. | Test reconnect: status operacji zmienia się z „nieznany” na wynik serwera. |

## 3. Odczyty a operacje wymagające autorytatywnego potwierdzenia

| Kategoria | Operacje | Można pokazać z cache? | Można ponawiać automatycznie? |
|---|---|---|---|
| **Odczyty** | kursy, historia kursu, salda, historia transakcji, profil | Tak, z czasem aktualizacji | Tak (bezpieczne, idempotentne) |
| **Zmiany wymagające potwierdzenia serwera** | rejestracja, kupno, sprzedaż | **Nie** — wynik zna tylko serwer | Tylko z tym samym `Idempotency-Key` |
| Logowanie / odświeżenie tokenu | login, refresh | Nie | Tak (nie zmienia danych biznesowych) |

## 4. Decyzja: operacje offline

**Operacje zmieniające dane offline są BLOKOWANE, a nie kolejkowane.**

Uzasadnienie: kupno/sprzedaż zależy od kursu w momencie wykonania. Kolejkowana intencja wykonana po godzinie
odbyłaby się po innym kursie, niż widział użytkownik, co jest gorsze niż jasna odmowa. Offline przycisk
„Kup/Sprzedaj” jest nieaktywny z komunikatem „Wymagane połączenie — transakcje wykonuje serwer po aktualnym kursie”.
Wyjątek: operacja **już wysłana**, której wynik jest nieznany, jest przechowywana lokalnie jako `UNKNOWN`
i rozstrzygana po odzyskaniu sieci (to nie jest kolejka nowych operacji).

## 5. Macierz scenariuszy sieciowych

Stany operacji po stronie klienta: `DRAFT → SENDING → CONFIRMED | REJECTED | UNKNOWN`.

| ID | Scenariusz | Co widzi użytkownik | Stan po stronie serwera | Oczekiwany wynik / zachowanie |
|---|---|---|---|---|
| S01 | Normalna praca — kupno | „Transakcja zrealizowana”, nowe saldo | 1 transakcja `COMPLETED`, salda zmienione | `201`, UI = stan serwera |
| S02 | **Utrata połączenia przed wysłaniem** | Przycisk nieaktywny, „Brak połączenia” | brak zmian | żadne żądanie nie wychodzi; nic nie jest kolejkowane |
| S03 | **Utrata połączenia po wysłaniu, przed dotarciem** | „Status nieznany — sprawdzamy…” | brak zmian (żądanie nie dotarło) | po reconnect: `GET /transactions/by-key/{key}` → `404` → ponowienie z tym samym kluczem → `201` (lub użytkownik anuluje) |
| S04 | **Utrata odpowiedzi po zapisie na serwerze** | „Status nieznany — sprawdzamy…” | transakcja `COMPLETED` | ponowienie z tym samym kluczem → serwer zwraca zapisany wynik (`200`, nagłówek `Idempotent-Replayed: true`); **brak drugiego kupna** |
| S05 | **Timeout** (serwer odpowiada > 15 s) | po 15 s „Operacja trwa dłużej niż zwykle — status nieznany” | może być zapisana lub nie | jak S03/S04: rozstrzygnięcie przez klucz; nigdy nowy klucz dla tej samej intencji |
| S06 | **Opóźniona odpowiedź** (5–15 s) | spinner + „Czekamy na potwierdzenie serwera”, przycisk zablokowany | transakcja zapisana | po odpowiedzi `201` → sukces; brak podwójnego kliknięcia |
| S07 | **Retry odczytu** (`GET /rates` → błąd 503) | krótki spinner, potem dane | brak zmian | do 3 ponowień z backoffem; po porażce dane z cache z etykietą |
| S08 | **Retry zapisu** (`POST /transactions` → 503 przed zapisem) | „Serwer chwilowo niedostępny — ponawiamy” | brak zmian | ponowienie **z tym samym kluczem**, max 3 razy; potem `UNKNOWN`/błąd z możliwością sprawdzenia |
| S09 | **Cache** — otwarcie aplikacji offline | kursy, salda, historia z etykietą „offline, aktualizacja: …” | brak zmian | brak fałszywie „aktualnych” danych; transakcje zablokowane |
| S10 | **Ponowne połączenie** | „Synchronizacja…” → „Dane aktualne” | stan autorytatywny | pobranie salda, historii, kursów; rozstrzygnięcie wszystkich `UNKNOWN`; dane serwera nadpisują cache |
| S11 | **Żądania konkurencyjne** — dwa urządzenia kupują jednocześnie za całe saldo | jedno: sukces, drugie: „Niewystarczające środki” | dokładnie 1 transakcja `COMPLETED` | blokada wiersza portfela; saldo ≥ 0 |
| S12 | Podwójne kliknięcie „Kup” | jedna operacja w toku | 1 transakcja | przycisk blokowany; ten sam klucz dla jednej intencji |
| S13 | Ten sam `Idempotency-Key`, inne dane (np. inna kwota) | „Błąd żądania” | brak zmian | `422 IDEMPOTENCY_KEY_REUSED` |
| S14 | Niedostępne API NBP | kursy z datą ostatniej publikacji + ostrzeżenie „Źródło kursów chwilowo niedostępne” | serwer używa swojej kopii tabeli | transakcje dozwolone, póki kopia jest z bieżącego dnia roboczego; inaczej `503 RATE_STALE`, salda bez zmian |
| S15 | Wygaśnięcie tokenu przy ponowieniu | niewidoczne dla użytkownika | brak zmian | refresh tokenu, ponowienie z tym samym kluczem |
| S16 | Nowa tabela NBP między wyceną a potwierdzeniem | „Kurs się zmienił: było 4,3120, jest 4,3250. Potwierdzić?” | brak zmian | `409 RATE_CHANGED`; po potwierdzeniu — **nowa** intencja, nowy klucz |
