# Lab 03 — Przypadki użycia, klasy i przepływ danych

Źródła diagramów (edytowalne, Mermaid) znajdują się w `docs/diagrams/*.mmd`; obok wyrenderowane pliki `.png`.
GitHub wyświetla pliki Mermaid bezpośrednio; edycja np. w [mermaid.live](https://mermaid.live).

## 1. Diagram przypadków użycia

![Przypadki użycia](diagrams/przypadki-uzycia.png)

Aktorzy: **Użytkownik** (aktor główny) i **API NBP** (system zewnętrzny, dostawca kursów).

| Przypadek użycia | Wymagania | Komponent odpowiedzialny |
|---|---|---|
| UC1 Rejestracja | FR-01 | `AuthView`, `User`, `Wallet` |
| UC11 Zasilenie konta symulowanym przelewem | FR-03, NFR-01 | `WalletView.deposit`, `TradeService.deposit` |
| UC2 Logowanie / wylogowanie | FR-02, FR-11, NFR-08 | `AuthService` (mobile), `AuthView` |
| UC3 Przeglądanie kursów | FR-04, NFR-04, NFR-05 | `RatesRepository`, `RatesView`, `RateService`, `NbpClient` |
| UC4 Historia kursu waluty | FR-05 | `RatesRepository`, `NbpClient` |
| UC5 Podgląd salda portfela | FR-06, NFR-05 | `WalletRepository`, `WalletView` |
| UC6 Kupno waluty | FR-07, FR-09, NFR-01, NFR-02, NFR-06, NFR-07 | `TradeService` (mobile i serwer), `IdempotencyService` |
| UC7 Sprzedaż waluty | FR-08, FR-09, NFR-01, NFR-02, NFR-06 | jak UC6 |
| UC8 Historia transakcji | FR-10 | `WalletRepository`, `TransactionView` |
| UC9 Synchronizacja po odzyskaniu sieci | NFR-10 | `SyncManager`, `NetworkMonitor` |
| UC10 Sprawdzenie statusu operacji o nieznanym wyniku | NFR-01, NFR-02 | `TradeService.resolveUnknown`, `GET /transactions/by-key/{key}` |

## 2. Diagram klas — aplikacja mobilna

![Klasy mobile](diagrams/klasy-mobile.png)

Kluczowe decyzje:
- `CachedData<T>` zawsze niesie `fetchedAt` i `source` — UI nie może pokazać danych z cache jako aktualnych.
- `PendingOperationStore` jest trwały (SQLite), więc operacja `UNKNOWN` przetrwa zamknięcie aplikacji.
- `ApiClient` ponawia automatycznie **tylko** odczyty; `post()` przyjmuje `idempotencyKey` i ponawia wyłącznie z tym samym kluczem.

## 3. Diagram klas — usługa sieciowa

![Klasy usługa](diagrams/klasy-usluga.png)

Kluczowe decyzje:
- autoryzacja w każdym widoku po stronie serwera (`request.user`) — ukrycie przycisku w aplikacji nie jest zabezpieczeniem,
- `TradeService.execute` działa w jednej transakcji DB (`transaction.atomic()` + `select_for_update()`),
- `IdempotencyRecord` przechowuje skrót treści żądania i gotową odpowiedź, aby powtórzenie zwróciło identyczny wynik.

## 4. Przepływ danych — odczyt (kursy walut)

![Przepływ odczytu](diagrams/przeplyw-odczyt.png)

Strategia **„najpierw cache, potem sieć”** (stale-while-revalidate): użytkownik od razu widzi ostatnie dane z etykietą
czasu, a po odpowiedzi serwera widok jest odświeżany. Granica integracji z NBP jest wyłącznie po stronie usługi
(`NbpClient`), z własnym timeoutem 5 s i kopią tabel w bazie.

## 5. Przepływ danych — operacja zmieniająca dane (kupno)

![Przepływ zapisu](diagrams/przeplyw-zapis.png)

## 6. Komponent rozstrzygający o wyniku operacji

**O tym, czy kupno/sprzedaż się udała, rozstrzyga wyłącznie usługa — dokładnie: zatwierdzona (COMMIT) transakcja
w PostgreSQL, w której jednocześnie zmieniono salda, zapisano transakcję i klucz idempotencji.**

Aplikacja mobilna jedynie *dowiaduje się* o wyniku. Dopóki go nie zna, operacja ma status `UNKNOWN`.

![Stany operacji](diagrams/stany-operacji.png)

## 7. Odkrywanie autorytatywnego wyniku po ponownym połączeniu

1. `NetworkMonitor` zgłasza powrót sieci → `SyncManager.syncAll()`.
2. Dla każdej operacji `UNKNOWN` z `PendingOperationStore`:
   - `GET /api/v1/transactions/by-key/{idempotencyKey}`
     - `200` → transakcja istnieje → status `CONFIRMED`, pokaż wynik z serwera;
     - `404` → żądanie nie dotarło lub zostało odrzucone przed zapisem → **ponów `POST` z tym samym kluczem**
       (nowy kurs? serwer zwróci `409 RATE_CHANGED` → użytkownik decyduje);
     - `409 IN_PROGRESS` → pierwsze żądanie wciąż jest przetwarzane → odczekaj `Retry-After` i sprawdź ponownie.
3. Pobierz `GET /wallet` i `GET /transactions` — **stan serwera nadpisuje cache**, nigdy odwrotnie.
4. Pokaż użytkownikowi podsumowanie: „Zsynchronizowano. Operacja z 20:14 — zrealizowana.”

## 8. Opis jednego pełnego przepływu — „Kupno 100 EUR z utratą odpowiedzi”

1. Użytkownik (saldo 10 000 PLN po wcześniejszym zasileniu konta) wybiera EUR, wpisuje 100. Aplikacja pokazuje wycenę z tabeli `238/C/NBP/2026`:
   100 × 4,3120 = 431,20 PLN.
2. Użytkownik potwierdza. Aplikacja tworzy klucz `7f3c…`, zapisuje operację `SENDING` i wysyła `POST /transactions`.
3. Serwer: token poprawny → klucz nowy → blokada wiersza salda → 431,20 ≤ 10 000 → zmiana sald → zapis transakcji
   i klucza → COMMIT. Odpowiedź `201`.
4. W tym momencie telefon zmienia komórkę LTE, połączenie TCP zostaje zerwane. Po 15 s klient zgłasza timeout.
5. Aplikacja: status `UNKNOWN`, komunikat „Nie otrzymaliśmy potwierdzenia. Sprawdzimy wynik po odzyskaniu połączenia.
   Nie powtarzaj operacji.” Saldo pokazane z etykietą „może być nieaktualne”.
6. Po 30 s sieć wraca. `GET /transactions/by-key/7f3c…` → `200 COMPLETED`.
7. Aplikacja: „Kupno 100 EUR zrealizowane”, saldo z serwera: 9 568,80 PLN, 100,00 EUR. W bazie jest **jedna** transakcja.
