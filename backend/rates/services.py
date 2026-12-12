"""Kopia kursów NBP po stronie serwera: odświeżanie co ≤ RATE_MAX_AGE_SECONDS i praca przy niedostępnym NBP."""
from dataclasses import dataclass
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.errors import ApiError

from .models import Rate, RateTable
from .nbp_client import NbpNotFound, NbpUnavailable, nbp


@dataclass
class CurrentRates:
    table: RateTable
    stale: bool  # True = NBP nie odpowiedziało, używamy ostatniej kopii (pole sourceStale w API)


def previous_business_day(today: date) -> date:
    """Ostatni dzień roboczy (pn–pt) przed `today`. Uproszczenie: bez świąt państwowych."""
    day = today - timedelta(days=1)
    while day.weekday() >= 5:  # 5 = sobota, 6 = niedziela
        day -= timedelta(days=1)
    return day


def is_tradeable(current: CurrentRates) -> bool:
    """Czy wolno wyceniać transakcję po tej tabeli (NFR-07, S14).

    Świeża kopia (potwierdzona w NBP ≤ 15 min temu) — zawsze tak.
    Kopia nieświeża (NBP niedostępne) — tylko jeśli nie jest starsza niż poprzedni dzień roboczy.
    """
    if not current.stale:
        return True
    return current.table.effective_date >= previous_business_day(timezone.localdate())


def _latest_table_c():
    return RateTable.objects.filter(table_type=RateTable.TYPE_C).order_by("-effective_date", "-fetched_at").first()


@transaction.atomic
def save_table_c(data) -> RateTable:
    """Zapis tabeli C. Upsert (INSERT … ON CONFLICT), więc dwa równoległe odświeżenia nie kolidują."""
    now = timezone.now()
    table = RateTable(
        table_no=data["no"],
        table_type=RateTable.TYPE_C,
        effective_date=data["effectiveDate"],
        trading_date=data.get("tradingDate"),
        fetched_at=now,
    )
    RateTable.objects.bulk_create(
        [table], update_conflicts=True, unique_fields=["table_no"], update_fields=["fetched_at"]
    )
    Rate.objects.bulk_create(
        [
            Rate(table_id=table.table_no, code=r["code"], currency_name=r["currency"], bid=r["bid"], ask=r["ask"])
            for r in data["rates"]
        ],
        update_conflicts=True,
        unique_fields=["table", "code"],
        update_fields=["currency_name", "bid", "ask"],
    )
    return RateTable.objects.get(pk=table.table_no)


def refresh_table_c() -> RateTable:
    """Pobiera tabelę C z NBP i zapisuje kopię. Rzuca NbpUnavailable."""
    data = nbp.fetch_table_c()
    try:
        return save_table_c(data)
    except (KeyError, TypeError) as exc:
        raise NbpUnavailable("Nieoczekiwany format tabeli C") from exc


def get_current_rates() -> CurrentRates:
    """Aktualna tabela C: z kopii, jeśli świeża; inaczej z NBP; gdy NBP nie odpowiada — ostatnia kopia."""
    latest = _latest_table_c()
    max_age = timedelta(seconds=settings.RATE_MAX_AGE_SECONDS)
    if latest and timezone.now() - latest.fetched_at <= max_age:
        return CurrentRates(latest, stale=False)
    try:
        return CurrentRates(refresh_table_c(), stale=False)
    except NbpUnavailable:
        if latest:
            return CurrentRates(latest, stale=True)
        raise ApiError(503, "RATE_STALE", "Brak kursów: źródło NBP jest chwilowo niedostępne")


def get_history(code: str, days: int):
    """Kursy średnie (tabela A) z ostatnich `days` dni, rosnąco po dacie. Przy awarii NBP — z kopii w bazie."""
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    try:
        data = nbp.fetch_history_a(code, start, end)
        points = [(r["effectiveDate"], r["mid"]) for r in data["rates"]]
        _save_history_a(code, data["currency"], data["rates"])
    except NbpNotFound:
        raise ApiError(404, "NOT_FOUND", f"Brak notowań waluty {code} w tym okresie")
    except (NbpUnavailable, KeyError, TypeError):
        rows = Rate.objects.filter(
            table__table_type=RateTable.TYPE_A,
            code=code,
            table__effective_date__range=(start, end),
        ).values_list("table__effective_date", "mid")
        points = [(d.isoformat(), mid) for d, mid in rows]
        if not points:
            raise ApiError(503, "RATE_STALE", "Źródło kursów NBP jest chwilowo niedostępne")
    return sorted(points)


@transaction.atomic
def _save_history_a(code, currency_name, rates):
    """Kopia notowań tabeli A — z niej korzystamy, gdy NBP nie odpowiada."""
    now = timezone.now()
    RateTable.objects.bulk_create(
        [RateTable(table_no=r["no"], table_type=RateTable.TYPE_A, effective_date=r["effectiveDate"], fetched_at=now)
         for r in rates],
        update_conflicts=True,
        unique_fields=["table_no"],
        update_fields=["fetched_at"],
    )
    Rate.objects.bulk_create(
        [Rate(table_id=r["no"], code=code, currency_name=currency_name, mid=r["mid"]) for r in rates],
        update_conflicts=True,
        unique_fields=["table", "code"],
        update_fields=["mid"],
    )
