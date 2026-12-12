"""FR-03, FR-06, NFR-01 (zasilenie konta), autoryzacja per użytkownik."""
import uuid

import pytest

from tests.conftest import balances, client_for, deposit
from wallet.models import IdempotencyKey, Transaction

pytestmark = pytest.mark.django_db


def test_new_wallet_has_zero_pln(auth_api):
    r = auth_api.get("/api/v1/wallet")
    assert r.status_code == 200
    assert r.json()["balances"] == [{"currency": "PLN", "amount": "0.00", "version": 0}]
    assert "serverTime" in r.json()


def test_deposit_increases_balance_and_is_recorded(auth_api, user):
    r = deposit(auth_api, "500.00")
    assert r.status_code == 201
    body = r.json()
    tx = body["transaction"]
    assert tx["type"] == "DEPOSIT"
    assert (tx["sourceCurrency"], tx["targetCurrency"], tx["targetAmount"], tx["rate"]) == ("PLN", "PLN", "500.00",
                                                                                          "1.0000")
    assert tx["rateTableNo"] is None
    assert body["balances"] == [{"currency": "PLN", "amount": "500.00", "version": 1}]
    assert balances(auth_api) == {"PLN": "500.00"}


def test_deposit_replay_same_key_does_not_change_balance(auth_api, user):
    key = uuid.uuid4()
    first = deposit(auth_api, "500.00", key)
    second = deposit(auth_api, "500", key)  # ta sama kwota w innym zapisie = ta sama treść
    assert first.status_code == 201
    assert second.status_code == 200
    assert second["Idempotent-Replayed"] == "true"
    assert second.json() == first.json()
    assert balances(auth_api) == {"PLN": "500.00"}
    assert Transaction.objects.filter(user=user).count() == 1


def test_deposit_same_key_different_amount_422(auth_api):
    key = uuid.uuid4()
    deposit(auth_api, "500.00", key)
    r = deposit(auth_api, "600.00", key)
    assert r.status_code == 422
    assert r.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert balances(auth_api) == {"PLN": "500.00"}


@pytest.mark.parametrize("amount", ["0.99", "100000.01", "0", "-5", "12.345", "abc"])
def test_deposit_amount_validation(auth_api, amount):
    r = deposit(auth_api, amount)
    assert r.status_code == 422
    assert r.json()["code"] == "VALIDATION_ERROR"
    assert balances(auth_api) == {"PLN": "0.00"}


def test_deposit_rejects_json_number(auth_api):
    r = auth_api.post("/api/v1/wallet/deposits", {"amount": 500.0}, format="json",
                      HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert r.status_code == 422


@pytest.mark.parametrize("amount", ["1", "100000.00"])
def test_deposit_limits_inclusive(auth_api, amount):
    assert deposit(auth_api, amount).status_code == 201


@pytest.mark.parametrize("header", [None, "nie-uuid"])
def test_deposit_requires_idempotency_key(auth_api, header):
    extra = {"HTTP_IDEMPOTENCY_KEY": header} if header else {}
    r = auth_api.post("/api/v1/wallet/deposits", {"amount": "10.00"}, format="json", **extra)
    assert r.status_code == 400
    assert r.json()["code"] == "IDEMPOTENCY_KEY_MISSING"
    assert IdempotencyKey.objects.count() == 0


def test_wallet_shows_only_own_balances(auth_api, make_user):
    other = client_for(make_user())
    deposit(other, "999.00")
    assert balances(auth_api) == {"PLN": "0.00"}


def test_same_key_from_two_users_is_independent(auth_api, make_user):
    key = uuid.uuid4()
    other = client_for(make_user())
    assert deposit(auth_api, "10.00", key).status_code == 201
    assert deposit(other, "20.00", key).status_code == 201  # klucz jest unikalny per użytkownik
