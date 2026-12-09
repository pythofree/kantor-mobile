# Lab 01 — Konfiguracja projektu i architektura

## 1. Decyzja o temacie

Wybrany temat: **Mobilny system wymiany walut (KantorMobile)** — temat podstawowy.

Uzasadnienie:
- dostępne, publiczne i bezpłatne źródło danych zewnętrznych: **API NBP** (bez klucza API),
- operacja kupna/sprzedaży dobrze ilustruje główny problem przedmiotu: zmiana pieniężna, której wynik
  po utracie odpowiedzi jest niepewny i nie może zostać wykonana dwa razy,
- zgodność ze stosem znanym zespołowi (Python/Django, React Native).

## 2. Komponenty systemu i właściciele danych

![Architektura](diagrams/architektura.png)

| Komponent | Odpowiedzialność | Właściciel danych |
|---|---|---|
| **Aplikacja mobilna** (React Native) | UI, logowanie, prezentacja kursów i salda, składanie zleceń, cache lokalny, wykrywanie stanu sieci, wyświetlanie statusu operacji | Właściciel **kopii lokalnej** (cache) — dane nieautorytatywne, zawsze z czasem aktualizacji |
| **Usługa sieciowa / API** (Django REST) | uwierzytelnianie (JWT), autoryzacja, walidacja, wycena po kursie NBP, transakcyjna zmiana sald, idempotencja żądań, cache kursów NBP | **Autorytatywny** właściciel kont, sald i transakcji |
| **Baza danych** (PostgreSQL) | trwały zapis użytkowników, portfeli, transakcji, kluczy idempotencji, kopii kursów | przechowuje stan autorytatywny usługi |
| **API NBP** (zewnętrzne) | publikacja kursów średnich (tabela A) i kursów kupna/sprzedaży (tabela C) | **NBP** — autorytatywny właściciel kursów; nasz system ich nie zmienia |

Zasada: aplikacja mobilna **nigdy** nie łączy się bezpośrednio z API NBP. Kursy przechodzą przez naszą usługę, aby
wycena transakcji była liczona po tym samym kursie, który zna serwer.

## 3. Ścieżka żądania przez segment sieci mobilnej

![Ścieżka żądania](diagrams/sciezka-zadania.png)

Przykład: użytkownik naciska „Kup 100 EUR”.

1. **Aplikacja** generuje `Idempotency-Key` (UUID v4), zapisuje lokalnie operację jako `PENDING` i wysyła
   `POST /api/v1/transactions` z tokenem JWT.
2. **Radio urządzenia → stacja bazowa** (eNodeB/gNB, LTE/5G) — segment najbardziej zawodny: zanik zasięgu,
   przełączanie komórek (handover), zmiana Wi-Fi ↔ LTE i zmiana adresu IP, duże i zmienne opóźnienie.
3. **Sieć rdzeniowa operatora** (EPC/5GC, bramy P-GW/UPF) — często **CGNAT**, który zrywa bezczynne połączenia TCP.
4. **Internet** → DNS → **TLS 1.3** z serwerem usługi.
5. **API** sprawdza token, waliduje dane, sprawdza `Idempotency-Key`, w jednej transakcji DB zmienia salda
   i zapisuje transakcję, zatwierdza (COMMIT).
6. Odpowiedź `201 Created` wraca tą samą drogą. **Może nie dotrzeć** — wtedy serwer zmienił stan,
   a klient o tym nie wie. Ten przypadek jest rozstrzygany przez ponowienie z tym samym kluczem
   albo przez `GET /api/v1/transactions/by-key/{key}` (patrz Lab 04).

Miejsca awarii: (a) przed wysłaniem — brak sieci, (b) w trakcie wysyłania — żądanie nie dotarło,
(c) po zapisie na serwerze — utracona odpowiedź, (d) wolna sieć — timeout klienta,
(e) błąd usługi 5xx, (f) niedostępne API NBP.

## 4. Scenariusze użytkownika

### Scenariusze normalne

**N1 — Sprawdzenie kursów.** Zalogowany użytkownik otwiera ekran „Kursy”. Aplikacja pobiera
`GET /rates` z usługi, która zwraca kursy NBP (tabela C) z datą publikacji. Aplikacja pokazuje kursy
i zapisuje je w cache z czasem pobrania.

**N2 — Kupno waluty.** Użytkownik z saldem 1000 PLN kupuje 100 EUR. Aplikacja pokazuje wycenę, użytkownik
potwierdza, usługa w jednej transakcji odejmuje PLN i dodaje EUR, zapisuje transakcję i zwraca `201`.
Aplikacja pokazuje „Transakcja zrealizowana” i nowe salda zwrócone przez serwer.

### Scenariusze przerwane problemem sieciowym

**P1 — Kursy bez sieci.** Użytkownik w metrze otwiera „Kursy”. Żądanie kończy się błędem sieci.
Aplikacja pokazuje ostatnie kursy z cache z wyraźnym oznaczeniem
„Dane offline — aktualizacja: 09.12.2026 08:20” i blokuje przycisk „Kup/Sprzedaj”.

**P2 — Utrata odpowiedzi po kupnie.** Użytkownik kupuje 100 EUR, serwer zapisuje transakcję,
ale odpowiedź ginie (handover / zerwane połączenie). Po timeoucie aplikacja **nie** pokazuje sukcesu ani porażki,
tylko „Status nieznany — sprawdzamy…”. Po odzyskaniu sieci ponawia żądanie z **tym samym** `Idempotency-Key`;
serwer nie wykonuje kupna drugi raz, tylko zwraca zapisany wynik. Aplikacja pokazuje sukces i prawdziwe saldo.

## 5. Wstępna lista ryzyk

| # | Ryzyko | Skutek | Prawdopodobieństwo | Działanie ograniczające |
|---|---|---|---|---|
| R1 | Utrata połączenia przed wysłaniem | operacja nie trafia na serwer | wysokie | wykrywanie stanu sieci, blokada zleceń offline, czytelny komunikat |
| R2 | **Niepewny wynik po utracie odpowiedzi** | podwójne kupno przy ponowieniu albo fałszywa informacja o błędzie | średnie | `Idempotency-Key`, odpytanie statusu, stan „nieznany” w UI |
| R3 | **Nieaktualne dane** (kursy, saldo z cache) | decyzja użytkownika na starych danych | wysokie | czas aktualizacji przy danych, serwer wycenia po własnym kursie, kontrola wieku kursu |
| R4 | Timeout / wolna sieć | użytkownik naciska przycisk wielokrotnie | wysokie | blokada przycisku, jeden klucz na intencję, wskaźnik postępu |
| R5 | Niedostępność API NBP | brak nowych kursów | niskie | cache kursów po stronie serwera, oznaczenie daty kursu, blokada transakcji przy zbyt starym kursie |
| R6 | Żądania konkurencyjne (dwa urządzenia) | ujemne saldo, podwójne wydanie środków | niskie | transakcja DB + `SELECT … FOR UPDATE`, ograniczenie `saldo ≥ 0` |
| R7 | Wygaśnięcie tokenu w trakcie operacji | odrzucenie `401` | średnie | odświeżanie tokenu przed ponowieniem z tym samym kluczem |
| R8 | Zespół jednoosobowy | ryzyko terminów | wysokie | priorytet na ścieżkę krytyczną: kurs → kupno → odporność |
| R9 | Wyciek sekretów do Git | bezpieczeństwo | niskie | `.env` w `.gitignore`, `.env.example` |
