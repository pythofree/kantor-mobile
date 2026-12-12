"""FR-04, FR-05, NFR-07, S07/S14 (część serwerowa)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from rates.models import RateTable
from rates.services import previous_business_day
from tests.conftest import TABLE_NO

pytestmark = pytest.mark.django_db


def test_rates_returns_table_c(auth_api, fake_nbp):
    r = auth_api.get("/api/v1/rates")
    assert r.status_code == 200
    body = r.json()
    assert body["tableNo"] == TABLE_NO
    assert body["sourceStale"] is False
    eur = next(x for x in body["rates"] if x["code"] == "EUR")
    assert eur == {"code": "EUR", "currency": "euro", "bid": "4.2266", "ask": "4.3120"}


def test_rates_are_cached_for_max_age(auth_api, fake_nbp):
    auth_api.get("/api/v1/rates")
    auth_api.get("/api/v1/rates")
    assert fake_nbp.calls == 1  # druga odpowiedź z kopii serwera

    RateTable.objects.update(fetched_at=timezone.now() - timedelta(minutes=16))
    auth_api.get("/api/v1/rates")
    assert fake_nbp.calls == 2  # kopia starsza niż 15 min → odświeżenie


def test_nbp_down_returns_last_copy_marked_stale(auth_api, fake_nbp):
    auth_api.get("/api/v1/rates")
    RateTable.objects.update(fetched_at=timezone.now() - timedelta(hours=1))
    fake_nbp.down = True
    r = auth_api.get("/api/v1/rates")
    assert r.status_code == 200
    assert r.json()["sourceStale"] is True
    assert r.json()["tableNo"] == TABLE_NO


def test_nbp_down_without_copy_returns_503(auth_api, fake_nbp):
    fake_nbp.down = True
    r = auth_api.get("/api/v1/rates")
    assert r.status_code == 503
    assert r.json()["code"] == "RATE_STALE"


def test_history_sorted_by_date(auth_api):
    r = auth_api.get("/api/v1/rates/EUR/history?days=30")
    assert r.status_code == 200
    assert r.json() == {"code": "EUR", "points": [
        {"effectiveDate": "2026-12-02", "mid": "4.2650"},
        {"effectiveDate": "2026-12-03", "mid": "4.2700"},
    ]}


def test_history_unknown_currency_404(auth_api):
    assert auth_api.get("/api/v1/rates/XYZ/history").status_code == 404
    assert auth_api.get("/api/v1/rates/eur/history").status_code == 404


@pytest.mark.parametrize("days", ["0", "94", "abc"])
def test_history_days_validation(auth_api, days):
    assert auth_api.get(f"/api/v1/rates/EUR/history?days={days}").status_code == 422


def test_history_served_from_copy_when_nbp_down(auth_api, fake_nbp, monkeypatch):
    # notowania z atrapy mają stałe daty — „dzisiaj” ustawiamy tuż po nich
    monkeypatch.setattr(timezone, "localdate", lambda: timezone.datetime(2026, 12, 4).date())
    first = auth_api.get("/api/v1/rates/EUR/history?days=10").json()
    fake_nbp.down = True
    r = auth_api.get("/api/v1/rates/EUR/history?days=10")
    assert r.status_code == 200
    assert r.json() == first


@pytest.mark.parametrize("today, expected", [
    ("2026-12-15", "2026-12-14"),  # wtorek → poniedziałek
    ("2026-12-14", "2026-12-11"),  # poniedziałek → piątek
    ("2026-12-13", "2026-12-11"),  # niedziela → piątek
])
def test_previous_business_day(today, expected):
    d = timezone.datetime.fromisoformat(today).date()
    assert previous_business_day(d).isoformat() == expected
