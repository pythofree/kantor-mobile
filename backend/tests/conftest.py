import copy
import uuid
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from rates import services as rate_services
from rates.nbp_client import NbpNotFound, NbpUnavailable
from wallet.services import create_wallet

TABLE_NO = "238/C/NBP/2026"


def table_c(no=TABLE_NO, eur_ask="4.3120", eur_bid="4.2266", effective_date=None):
    return {
        "table": "C",
        "no": no,
        "tradingDate": timezone.localdate().isoformat(),
        "effectiveDate": (effective_date or timezone.localdate()).isoformat(),
        "rates": [
            {"currency": "euro", "code": "EUR", "bid": Decimal(eur_bid), "ask": Decimal(eur_ask)},
            {"currency": "dolar amerykański", "code": "USD", "bid": Decimal("3.5941"), "ask": Decimal("3.6667")},
            {"currency": "jen (Japonia)", "code": "JPY", "bid": Decimal("0.0231"), "ask": Decimal("0.0236")},
        ],
    }


class FakeNbp:
    """Atrapa API NBP: testy nigdy nie łączą się z prawdziwym NBP."""

    def __init__(self):
        self.table = table_c()
        self.down = False
        self.calls = 0
        self.history = {
            "EUR": [("002/A/NBP/2026", "2026-12-03", "4.2700"), ("001/A/NBP/2026", "2026-12-02", "4.2650")],
        }

    def fetch_table_c(self):
        self.calls += 1
        if self.down:
            raise NbpUnavailable("atrapa: NBP wyłączone")
        return copy.deepcopy(self.table)

    def fetch_history_a(self, code, start, end):
        if self.down:
            raise NbpUnavailable("atrapa: NBP wyłączone")
        if code not in self.history:
            raise NbpNotFound(code)
        return {
            "currency": "euro", "code": code,
            "rates": [{"no": no, "effectiveDate": d, "mid": Decimal(mid)} for no, d, mid in self.history[code]],
        }


@pytest.fixture(autouse=True)
def fake_nbp(monkeypatch):
    fake = FakeNbp()
    monkeypatch.setattr(rate_services, "nbp", fake)
    return fake


@pytest.fixture
def make_user(db):
    def _make(email=None, password="tajne-haslo-123"):
        user = User.objects.create_user(email=email or f"{uuid.uuid4().hex[:8]}@example.com", password=password)
        create_wallet(user)
        return user
    return _make


@pytest.fixture
def user(make_user):
    return make_user("jan@example.com")


def client_for(user) -> APIClient:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def auth_api(user):
    return client_for(user)


def deposit(client, amount, key=None):
    return client.post("/api/v1/wallet/deposits", {"amount": amount}, format="json",
                       HTTP_IDEMPOTENCY_KEY=str(key or uuid.uuid4()))


def trade(client, side, currency, amount, table_no=TABLE_NO, key=None):
    return client.post(
        "/api/v1/transactions",
        {"side": side, "currency": currency, "amount": amount, "rateTableNo": table_no},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(key or uuid.uuid4()),
    )


def balances(client) -> dict:
    return {b["currency"]: b["amount"] for b in client.get("/api/v1/wallet").json()["balances"]}
