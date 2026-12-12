"""FR-07..FR-10, NFR-01, NFR-07; scenariusze S04, S13, S14, S16 (część serwerowa)."""
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from rates.models import RateTable
from tests.conftest import TABLE_NO, balances, client_for, deposit, table_c, trade
from wallet.models import Transaction

pytestmark = pytest.mark.django_db


@pytest.fixture
def funded(auth_api):
    deposit(auth_api, "10000.00")
    return auth_api


def expire_rate_copy():
    RateTable.objects.update(fetched_at=timezone.now() - timedelta(hours=1))


def test_buy_uses_ask_and_rounds(funded, user):
    r = trade(funded, "BUY", "EUR", "100.00")
    assert r.status_code == 201
    tx = r.json()["transaction"]
    assert tx["type"] == "BUY"
    assert (tx["sourceCurrency"], tx["sourceAmount"]) == ("PLN", "431.20")  # 100 × 4,3120
    assert (tx["targetCurrency"], tx["targetAmount"]) == ("EUR", "100.00")
    assert tx["rate"] == "4.3120"
    assert tx["rateTableNo"] == TABLE_NO
    assert tx["status"] == "COMPLETED"
    assert balances(funded) == {"PLN": "9568.80", "EUR": "100.00"}


def test_round_half_up(funded, fake_nbp):
    # 0,05 EUR × 4,3130 = 0,21565 → 0,22 (ROUND_HALF_UP)
    fake_nbp.table = table_c(eur_ask="4.3130")
    r = trade(funded, "BUY", "EUR", "0.05")
    assert r.json()["transaction"]["sourceAmount"] == "0.22"


def test_sell_uses_bid(funded):
    trade(funded, "BUY", "EUR", "100.00")
    r = trade(funded, "SELL", "EUR", "50.00")
    assert r.status_code == 201
    tx = r.json()["transaction"]
    assert (tx["sourceCurrency"], tx["sourceAmount"]) == ("EUR", "50.00")
    assert (tx["targetCurrency"], tx["targetAmount"]) == ("PLN", "211.33")  # 50 × 4,2266 = 211,33
    assert tx["rate"] == "4.2266"
    assert balances(funded) == {"PLN": "9780.13", "EUR": "50.00"}


def test_insufficient_funds_changes_nothing(auth_api, user):
    deposit(auth_api, "100.00")
    key = uuid.uuid4()
    r = trade(auth_api, "BUY", "EUR", "100.00", key=key)
    assert r.status_code == 422
    assert r.json() == {"code": "INSUFFICIENT_FUNDS", "message": "Niewystarczające saldo PLN",
                        "details": {"currency": "PLN", "required": "431.20", "available": "100.00"}}
    assert balances(auth_api) == {"PLN": "100.00"}
    assert Transaction.objects.filter(user=user).count() == 1  # tylko DEPOSIT
    # odrzucona operacja nie zostawia klucza → by-key = 404 („nic się nie zmieniło”)
    assert auth_api.get(f"/api/v1/transactions/by-key/{key}").status_code == 404


def test_sell_more_than_owned(funded):
    r = trade(funded, "SELL", "USD", "1.00")
    assert r.status_code == 422
    assert r.json()["code"] == "INSUFFICIENT_FUNDS"


def test_amount_too_small_in_pln(funded):
    r = trade(funded, "BUY", "JPY", "0.01")  # 0,01 × 0,0236 = 0,000236 PLN → 0,00
    assert r.status_code == 422
    assert r.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("payload", [
    {"side": "HOLD", "currency": "EUR", "amount": "1.00", "rateTableNo": TABLE_NO},
    {"side": "BUY", "currency": "PLN", "amount": "1.00", "rateTableNo": TABLE_NO},
    {"side": "BUY", "currency": "eur", "amount": "1.00", "rateTableNo": TABLE_NO},
    {"side": "BUY", "currency": "EUR", "amount": "0.00", "rateTableNo": TABLE_NO},
    {"side": "BUY", "currency": "EUR", "amount": "1.00"},
])
def test_trade_validation(funded, payload):
    r = funded.post("/api/v1/transactions", payload, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert r.status_code == 422
    assert r.json()["code"] == "VALIDATION_ERROR"


def test_currency_not_in_table(funded):
    r = trade(funded, "BUY", "CHF", "1.00")
    assert r.status_code == 422


def test_trade_requires_idempotency_key(funded):
    r = funded.post("/api/v1/transactions",
                    {"side": "BUY", "currency": "EUR", "amount": "1.00", "rateTableNo": TABLE_NO}, format="json")
    assert r.status_code == 400
    assert r.json()["code"] == "IDEMPOTENCY_KEY_MISSING"


def test_s04_replay_returns_saved_result_without_second_buy(funded, user):
    key = uuid.uuid4()
    first = trade(funded, "BUY", "EUR", "100.00", key=key)
    second = trade(funded, "BUY", "EUR", "100.00", key=key)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second["Idempotent-Replayed"] == "true"
    assert second.json() == first.json()
    assert Transaction.objects.filter(user=user, type="BUY").count() == 1
    assert balances(funded) == {"PLN": "9568.80", "EUR": "100.00"}


def test_replay_works_even_after_rate_change_and_nbp_down(funded, fake_nbp):
    key = uuid.uuid4()
    first = trade(funded, "BUY", "EUR", "100.00", key=key)
    expire_rate_copy()
    fake_nbp.table = table_c(no="239/C/NBP/2026", eur_ask="4.4000")
    fake_nbp.down = True
    second = trade(funded, "BUY", "EUR", "100.00", key=key)
    assert second.status_code == 200
    assert second.json() == first.json()


def test_s13_same_key_different_amount(funded):
    key = uuid.uuid4()
    trade(funded, "BUY", "EUR", "100.00", key=key)
    r = trade(funded, "BUY", "EUR", "101.00", key=key)
    assert r.status_code == 422
    assert r.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert balances(funded) == {"PLN": "9568.80", "EUR": "100.00"}


def test_key_used_for_deposit_cannot_be_reused_for_trade(funded):
    key = uuid.uuid4()
    deposit(funded, "10.00", key)
    assert trade(funded, "BUY", "EUR", "1.00", key=key).json()["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_s16_rate_changed(funded, fake_nbp):
    trade(funded, "BUY", "EUR", "1.00")  # serwer ma kopię tabeli 238
    expire_rate_copy()
    fake_nbp.table = table_c(no="239/C/NBP/2026", eur_ask="4.3250")
    r = trade(funded, "BUY", "EUR", "100.00", table_no=TABLE_NO)
    assert r.status_code == 409
    assert r.json()["code"] == "RATE_CHANGED"
    assert r.json()["details"] == {"clientTableNo": TABLE_NO, "currentTableNo": "239/C/NBP/2026",
                                   "currency": "EUR", "rate": "4.3250"}
    # nowa intencja z nową tabelą i nowym kluczem przechodzi
    assert trade(funded, "BUY", "EUR", "100.00", table_no="239/C/NBP/2026").status_code == 201


def test_s14_nbp_down_recent_copy_allows_trade(funded, fake_nbp):
    trade(funded, "BUY", "EUR", "1.00")
    expire_rate_copy()
    fake_nbp.down = True
    r = trade(funded, "BUY", "EUR", "1.00")
    assert r.status_code == 201  # kopia z bieżącego dnia roboczego


def test_s14_nbp_down_old_copy_returns_503(funded, fake_nbp, user):
    trade(funded, "BUY", "EUR", "1.00")
    RateTable.objects.update(fetched_at=timezone.now() - timedelta(days=10),
                             effective_date=timezone.localdate() - timedelta(days=10))
    fake_nbp.down = True
    before = balances(funded)
    r = trade(funded, "BUY", "EUR", "1.00")
    assert r.status_code == 503
    assert r.json()["code"] == "RATE_STALE"
    assert balances(funded) == before


def test_history_keeps_applied_rate_after_rate_change(funded, fake_nbp):
    trade(funded, "BUY", "EUR", "100.00")
    expire_rate_copy()
    fake_nbp.table = table_c(no="239/C/NBP/2026", eur_ask="5.0000")
    funded.get("/api/v1/rates")  # serwer pobiera nową tabelę
    results = funded.get("/api/v1/transactions").json()["results"]
    buy = next(t for t in results if t["type"] == "BUY")
    assert (buy["rate"], buy["rateTableNo"], buy["sourceAmount"]) == ("4.3120", TABLE_NO, "431.20")


def test_history_newest_first_only_own_and_paginated(funded, make_user):
    other = client_for(make_user())
    deposit(other, "50.00")
    for _ in range(21):
        trade(funded, "BUY", "EUR", "1.00")
    page1 = funded.get("/api/v1/transactions").json()
    assert len(page1["results"]) == 20
    assert page1["next"] is not None
    page2 = funded.get("/api/v1/transactions?page=2").json()
    assert len(page2["results"]) == 2 and page2["next"] is None
    all_tx = page1["results"] + page2["results"]
    assert all_tx[-1]["type"] == "DEPOSIT" and all_tx[-1]["targetAmount"] == "10000.00"
    created = [t["createdAt"] for t in all_tx]
    assert created == sorted(created, reverse=True)


def test_by_key_returns_result_or_404(funded, make_user):
    key = uuid.uuid4()
    created = trade(funded, "BUY", "EUR", "100.00", key=key).json()
    r = funded.get(f"/api/v1/transactions/by-key/{key}")
    assert r.status_code == 200
    assert r.json() == created
    assert funded.get(f"/api/v1/transactions/by-key/{uuid.uuid4()}").status_code == 404
    # cudzy klucz → 404 (nie ujawniamy cudzych operacji)
    assert client_for(make_user()).get(f"/api/v1/transactions/by-key/{key}").status_code == 404


def test_by_key_after_key_purged_uses_transaction(funded):
    from wallet.models import IdempotencyKey
    key = uuid.uuid4()
    trade(funded, "BUY", "EUR", "100.00", key=key)
    IdempotencyKey.objects.all().delete()
    r = funded.get(f"/api/v1/transactions/by-key/{key}")
    assert r.status_code == 200
    assert r.json()["transaction"]["idempotencyKey"] == str(key)
