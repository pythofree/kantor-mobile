"""NFR-06, S11, S12 i równoległe ponowienia tego samego klucza — na prawdziwym PostgreSQL, w wielu wątkach.

transaction=True: każdy wątek ma własne połączenie i własne transakcje (jak osobne żądania HTTP),
więc testujemy prawdziwe blokady SELECT … FOR UPDATE i UNIQUE, a nie jedną transakcję testu.
"""
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from django.db import connection

from core.errors import ApiError
from tests.conftest import balances, client_for, deposit, trade
from wallet import idempotency, services
from wallet.models import Balance, Transaction

pytestmark = pytest.mark.django_db(transaction=True)


def in_thread(fn):
    """Wywołanie w osobnym wątku z zamknięciem jego połączenia DB na końcu."""
    def wrapper(*args):
        try:
            return fn(*args)
        finally:
            connection.close()
    return wrapper


def run_parallel(fn, n):
    barrier = threading.Barrier(n)

    @in_thread
    def task(i):
        barrier.wait()  # wszystkie wątki startują jednocześnie
        return fn(i)

    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(task, range(n)))


def test_nfr06_parallel_buys_never_overdraw(user):
    api = client_for(user)
    deposit(api, "1000.00")
    api.get("/api/v1/rates")  # kopia kursów przed startem wątków

    # 20 równoległych zakupów po 100 EUR (431,20 PLN) przy saldzie 1000 PLN → stać tylko na 2
    statuses = run_parallel(lambda i: trade(client_for(user), "BUY", "EUR", "100.00").status_code, 20)

    assert statuses.count(201) == 2
    assert statuses.count(422) == 18
    assert balances(api) == {"PLN": "137.60", "EUR": "200.00"}
    assert Transaction.objects.filter(user=user, type="BUY").count() == 2
    assert not Balance.objects.filter(amount__lt=0).exists()


def test_s11_two_devices_spend_whole_balance(user):
    api = client_for(user)
    deposit(api, "431.20")
    api.get("/api/v1/rates")
    statuses = run_parallel(lambda i: trade(client_for(user), "BUY", "EUR", "100.00").status_code, 2)
    assert sorted(statuses) == [201, 422]
    assert balances(api) == {"PLN": "0.00", "EUR": "100.00"}


def test_parallel_retries_with_same_key_execute_once(user):
    api = client_for(user)
    deposit(api, "10000.00")
    api.get("/api/v1/rates")
    key = uuid.uuid4()

    responses = run_parallel(lambda i: trade(client_for(user), "BUY", "EUR", "100.00", key=key), 10)
    statuses = [r.status_code for r in responses]

    assert statuses.count(201) == 1
    assert set(statuses) <= {200, 201, 409}
    tx_ids = {r.json()["transaction"]["id"] for r in responses if r.status_code in (200, 201)}
    assert len(tx_ids) == 1  # wszystkie odpowiedzi wskazują tę samą transakcję
    assert Transaction.objects.filter(user=user, type="BUY").count() == 1
    assert balances(api) == {"PLN": "9568.80", "EUR": "100.00"}


def test_in_progress_when_first_request_still_running(user, settings):
    settings.IDEMPOTENCY_LOCK_TIMEOUT_MS = 300
    key = uuid.uuid4()
    phash = idempotency.payload_hash({"op": "deposit", "amount": "10.00"})
    started, release = threading.Event(), threading.Event()

    def slow_operation():
        started.set()
        release.wait(10)  # pierwsze żądanie „utknęło” w trakcie transakcji
        tx = services.deposit(user, Decimal("10.00"), key)
        return tx, {"transactionId": str(tx.id)}

    def must_not_run():
        raise AssertionError("operacja wykonana drugi raz")

    first = threading.Thread(target=in_thread(lambda: idempotency.execute(user, key, phash, slow_operation)))
    first.start()
    assert started.wait(5)
    try:
        with pytest.raises(ApiError) as err:
            idempotency.execute(user, key, phash, must_not_run)
        assert err.value.http_status == 409
        assert err.value.code == "IN_PROGRESS"
        assert err.value.headers == {"Retry-After": "1"}
    finally:
        release.set()
        first.join()

    # pierwsze żądanie zakończone → ponowienie dostaje zapisany wynik
    result = idempotency.execute(user, key, phash, must_not_run)
    assert result.replayed and result.status == 200
    assert Transaction.objects.filter(user=user).count() == 1
