# KantorMobile — mobilny system wymiany walut

Projekt semestralny z przedmiotu **Zagadnienia sieciowe w systemach mobilnych** (Uniwersytet Vizja, 2026/2027).
Zespół: **L1_2026_ST_01**.

KantorMobile to aplikacja mobilna, w której zalogowany użytkownik sprawdza aktualne i historyczne kursy walut
z API Narodowego Banku Polskiego, posiada wirtualny portfel z saldami w kilku walutach, kupuje i sprzedaje waluty
oraz przegląda historię transakcji. Główny nacisk projektu to **poprawne zachowanie przy problemach sieciowych**:
utracie połączenia, timeoucie, utracie odpowiedzi, ponawianiu żądań, pracy offline i synchronizacji.

> Zasada nadrzędna: **jedynym źródłem prawdy o wyniku operacji jest serwer.**
> Aplikacja nigdy nie pokazuje sukcesu kupna/sprzedaży bez autorytatywnego potwierdzenia usługi,
> a ponowienie żądania nigdy nie wykonuje operacji dwa razy.

## Architektura w skrócie

```
[Aplikacja mobilna RN]  --HTTPS/JSON-->  [API Django REST]  --SQL-->  [PostgreSQL]
   cache lokalny                              |
   (SQLite/AsyncStorage)                      +--HTTPS-->  [API NBP] (kursy walut)
```

Szczegóły: [docs/01-architektura.md](docs/01-architektura.md).

## Stos technologiczny

| Warstwa | Technologia |
|---|---|
| Aplikacja mobilna | React Native (Expo), TypeScript |
| Cache lokalny | SQLite (expo-sqlite) / AsyncStorage |
| Usługa sieciowa | Python 3.12, Django 5, Django REST Framework, JWT (SimpleJWT) |
| Baza danych | PostgreSQL 16 |
| Dane zewnętrzne | [API NBP](https://api.nbp.pl/) — tabela A (kursy średnie), tabela C (kupno/sprzedaż) |
| Kontrakt API | OpenAPI 3 — [api/openapi.yaml](api/openapi.yaml) |
| Diagramy | Mermaid (pliki `.mmd` w `docs/diagrams/`, edytowalne) |

## Struktura repozytorium

```
.
├── README.md
├── .env.example            # wzór konfiguracji (bez sekretów)
├── api/openapi.yaml        # kontrakt REST API
├── backend/                # usługa Django (od Lab 05)
├── mobile/                 # aplikacja React Native (od Lab 06)
└── docs/
    ├── 01-architektura.md  # Lab 01: komponenty, ścieżka żądania, ryzyka, scenariusze
    ├── 02-wymagania.md     # Lab 02: wymagania + macierz scenariuszy sieciowych
    ├── 03-modele.md        # Lab 03: przypadki użycia, klasy, przepływy danych
    ├── 04-erd-api.md       # Lab 04: ERD, kontrakt API, idempotencja, plan (M1)
    └── diagrams/           # źródła .mmd i wyrenderowane .png
```

## Role w zespole (wstępne)

| Rola | Zakres | Osoba |
|---|---|---|
| Lider / architekt | architektura, kontrakt API, integracja, raporty milestone'ów | Andrei Maretski |
| Backend | Django, baza danych, transakcje, idempotencja, integracja NBP | Andrei Maretski |
| Mobile | React Native, cache, tryb offline, synchronizacja | Andrei Maretski |
| QA / testy sieciowe | macierz testów, symulacja awarii, dowody | Andrei Maretski |

Jeśli do zespołu dołączą kolejne osoby, role zostaną rozdzielone, a tabela zaktualizowana.

## Milestone'y

| Milestone | Tydzień | Zakres | Status |
|---|---|---|---|
| M1 Analiza i projekt | 4 | wymagania, UML, ERD, kontrakt API, scenariusze awarii | w trakcie |
| M2 Prototyp klient-serwer | 8 | aplikacja + API + baza + logowanie + NBP | — |
| M3 Odporność sieciowa | 13 | timeout, retry, idempotencja, cache, offline, synchronizacja, testy | — |
| M4 System końcowy | 15 | pełny system, raport, prezentacja, demo na żywo | — |

## Uruchomienie

Konfiguracja: skopiuj `.env.example` do `.env` i uzupełnij wartości. **Plik `.env` nie trafia do repozytorium.**

- Backend (Django + PostgreSQL w `docker compose`): [backend/README.md](backend/README.md)
- Aplikacja mobilna: instrukcja zostanie dodana w Lab 06.

## Dokumentacja M1

Raport M1 (na podstawie szablonu przedmiotu): [docs/raport/KantorMobile_M1_dokumentacja.pdf](docs/raport/KantorMobile_M1_dokumentacja.pdf)
(wersja edytowalna: `.docx` w tym samym katalogu).
