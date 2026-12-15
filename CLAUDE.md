# CLAUDE.md — kontekst projektu KantorMobile

Komunikuj się z użytkownikiem (Andrei Maretski) **po rosyjsku**. Kod, komentarze, commity i dokumentacja projektu — **po polsku** (dokumentacja) / angielsku (nazwy w kodzie).

## Przedmiot i wymagania prowadzącego
- Przedmiot: **Zagadnienia sieciowe w systemach mobilnych**, Uniwersytet Vizja, prowadzący **Marcin Kacprowicz**. Moodle: https://moodleti.vizja.pl/course/view.php?id=30
- Zespół L1_2026_ST_01 — Andrei pracuje **sam** (prowadzący na wykładzie 1 potwierdził, że praca indywidualna jest dozwolona).
- Zajęcia w piątki: wykład 8:15, laboratorium 9:00. **18.12.2026 tylko online.** Od 27.11 brak nowej teorii — zajęcia = praca nad projektem.
- Po 4.12 zostały 4 spotkania + spotkanie końcowe = **prezentacja i obrona projektu** (ok. 22.01.2027 — do potwierdzenia).
- **Zaliczenie wykładu = pytania z teorii podczas obrony projektu** (bez egzaminu).
- **AI dozwolone**, ale: (1) student musi rozumieć każdą linijkę kodu — prowadzący zapyta „co robi ta metoda”, „jak inaczej”, „zmień, żeby działało tak i tak”; (2) **w sprawozdaniu obowiązkowo informacja o użyciu AI** (jakie narzędzie, do czego). → Po każdym bloku kodu krótko wyjaśnij Andreiowi po rosyjsku, co i dlaczego.
- Nie wpisywać wymagań typu „dostępność 24/7” (prowadzący wprost ostrzegał).
- Pełna treść zadania „Projekt końcowy 2026” jest w Moodle; najważniejsze wymagania:
  - aplikacja: rejestracja, logowanie, **zasilenie konta symulowanym przelewem**, kursy aktualne i **archiwalne** z API NBP, kupno/sprzedaż, stan portfela, historia transakcji;
  - logika salda i transakcji **wyłącznie po stronie serwera**; wymiana + zmiana sald **spójnie (transakcyjnie)**;
  - transakcja zapisuje: rodzaj, walutę źródłową, docelową, kwotę, **zastosowany kurs**, datę i czas; zmiana kursów nie zmienia historii;
  - Android lub wieloplatformowo; HTTP/HTTPS; repozytorium Git; hasła nie jawnie; **brak sekretów w repo**; raport końcowy + prezentacja obowiązkowe.
  - Ocena: działanie 30%, projekt techniczny 20%, architektura/integracja 20%, UI 10%, dokumentacja/prezentacja 10%, dodatki 10% (np. tryb offline, wykresy, alerty kursowe, wiele języków).

## Status
- **M1 oddane** w Moodle 9.12.2026 (raport PDF + źródła diagramów). Brakuje w raporcie sekcji o użyciu AI — dodać w raporcie końcowym.
- Dokumentacja projektu: `docs/01-architektura.md` … `docs/04-erd-api.md`, diagramy Mermaid `docs/diagrams/*.mmd`, kontrakt `api/openapi.yaml` (źródło prawdy dla API).
- **Backend (tydzień 1) gotowy** (12.12.2026): wszystkie endpointy z `openapi.yaml`, 70 testów pytest (w tym równoległe) — opis i odstępstwa od ERD w `backend/README.md`. Postgres w compose na porcie **5433** (lokalnie na 5432 działa inny PostgreSQL). Python 3.12 przez `uv`.
- **Aplikacja Expo (tydzień 2) — szkielet gotowy** (15.12.2026): Expo SDK 58 + Expo Router, wszystkie ekrany M2, `ApiClient` (timeouty, retry odczytów, refresh JWT), `useOperation` (stany + Idempotency-Key), kwoty na BigInt — opis w `mobile/README.md`. Port 8000 lokalnie zajęty przez inny projekt → backend na 8001, adres w `mobile/.env`.

## Stos
- Backend: Python 3.12, Django 5, Django REST Framework, SimpleJWT, PostgreSQL 16 (docker compose), pytest.
- Mobile: React Native (Expo), TypeScript, expo-sqlite (cache), @react-native-community/netinfo.
- Konfiguracja przez `.env` (wzór `.env.example`), nigdy nie commitować `.env`.

## Kluczowe decyzje projektowe (nie zmieniać bez uzgodnienia)
- Serwer = jedyne źródło prawdy o wyniku operacji. Klient nigdy nie pokazuje sukcesu bez 2xx.
- Każda operacja zmieniająca saldo (`POST /transactions`, `POST /wallet/deposits`) wymaga nagłówka **`Idempotency-Key`** (UUID v4, jeden na intencję użytkownika). Tabela `idempotency_keys` (user_id, key, payload_hash, response). Ten sam klucz + ta sama treść → zapisana odpowiedź (`200`, `Idempotent-Replayed: true`); inna treść → `422 IDEMPOTENCY_KEY_REUSED`; równoległe → `409 IN_PROGRESS`.
- `GET /transactions/by-key/{key}` — odzyskanie wyniku po utraconej odpowiedzi.
- Kupno/sprzedaż w `transaction.atomic()` + `select_for_update()` na saldach; `CHECK amount >= 0`; kwoty `Decimal`/`NUMERIC`, nigdy float; zaokrąglenie ROUND_HALF_UP do 0,01.
- Kursy NBP: kupno po **ask**, sprzedaż po **bid** z **tabeli C**; archiwum z **tabeli A** (mid). Kopia tabeli na serwerze odświeżana co ≤15 min. Klient wysyła `rateTableNo`; inna tabela na serwerze → `409 RATE_CHANGED`; stara kopia + NBP niedostępne → `503 RATE_STALE`.
- Nowe konto ma saldo 0; zasilenie 1–100 000 PLN, zapis jako transakcja `DEPOSIT` (kurs 1,0000).
- Transakcja: `type` (BUY/SELL/DEPOSIT), `source_currency`, `target_currency`, `source_amount`, `target_amount`, `rate`, `rate_table_no`, `created_at`.
- Operacje zmieniające dane **offline są blokowane** (nie kolejkowane). Wysłana operacja bez odpowiedzi → stan `UNKNOWN`, rozstrzygany po reconnect przez `by-key`.
- Stany klienta: DRAFT → SENDING → CONFIRMED | REJECTED | UNKNOWN. Timeouty: odczyt 10 s, zapis 15 s. Retry odczytów 3× (1/2/4 s + jitter); zapisy tylko z tym samym kluczem.
- Błędy API: `{code, message, details}`.
- Macierz scenariuszy sieciowych S01–S16 w `docs/02-wymagania.md` — na M3 każdy scenariusz potrzebuje testu i dowodu.

## Plan (4 tygodnie)
1. **do 18.12** — backend (Lab 5, 7, 8, 9 + idempotencja z Lab 10): modele wg ERD, JWT, deposit, NBP A/C, kupno/sprzedaż, historia, testy (w tym równoległe zakupy).
2. **do 1.01** — aplikacja Expo (Lab 6, 8 → M2): ekrany login/rejestracja, kursy, archiwum z wykresem, portfel, zasilenie, kupno/sprzedaż, historia.
3. **do 15.01** — odporność sieciowa (Lab 10–12): timeouty, retry, UNKNOWN + by-key, cache SQLite z czasem aktualizacji, blokada offline, synchronizacja.
4. **do obrony** — testy S01–S16 z dowodami, raport końcowy (z sekcją o AI), instrukcja uruchomienia i użytkownika, prezentacja, próba demo (zerwanie sieci podczas kupna → UNKNOWN → reconnect → jedna transakcja w bazie).

## Tematy wykładów (pytania na obronie)
1. Środowisko mobilne heterogeniczne (urządzenia, OS, łączność); brak ścisłej definicji urządzenia mobilnego; lokalizacja = najważniejsza dana.
2–3. Strategia **INFORM** (klient zgłasza pozycję: czasowa = „bicie serca”, odległościowa, zmiana współrzędnych z osią Z, mieszana — Google Maps) vs **SEARCH** (rozgłaszanie na obszar: RCB, RDS; niepewna lokalizacja). IP ≠ lokalizacja (NAT operatora, VPN).
4. Zapytania zależne od pozycji: graf ulic vs promień; grafy zależne od środka transportu; algorytmy heurystyczne (genetyczne) — wynik prawdziwy, niekoniecznie optymalny; koszt zapytania = szukanie użytkownika + wykonanie + komunikacja (optymalizujemy tylko wykonanie: mniej danych, porcjami).
5. Wąskie gardło = odcinek klient–nadajnik (przepustowość współdzielona); **agent** (pośrednik po stronie serwera agregujący dane); **data on air** (rozgłaszanie, oszczędność baterii, koszt przepustowości); brak 100% dostępności.
6. Transakcje mobilne: ACID bez durability; **serwer koordynator** (2PC) zamiast komunikacji węzłów; heterogeniczność → REST/SOAP; zawodna komunikacja; długowieczność sesji (bank wylogowuje przy zmianie IP).
7. Odłączenia: **version stamp** (hash/timestamp — pobierz tylko zmienione rekordy, wykrywanie konfliktów) i **callback** (websocket); **replikacja** vs rozproszenie (przykład: meldunki vs PESEL); **migracja odpowiedzi**: zapytanie dla estymowanej pozycji / odrzucenie i ponowienie / odpowiedź porcjami. Dla kantoru prowadzący uznał, że agent i częste wersjonowanie nie są krytyczne.
8. **Geomarszrutyzacja** (GeoHost, GeoNode, GeoRouter — Imieliński & Goel): nakładka nad IP do rozsyłania depesz geograficznych.
