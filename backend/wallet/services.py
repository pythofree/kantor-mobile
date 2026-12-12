"""Logika sald i transakcji — wyłącznie po stronie serwera.

Funkcje deposit() i trade() muszą być wywoływane wewnątrz transaction.atomic()
(robi to idempotency.execute), aby zmiana sald i zapis transakcji były jednym COMMIT-em.
"""
from decimal import Decimal

from django.db import transaction

from core.errors import ApiError
from core.money import round_money
from rates.services import CurrentRates, is_tradeable

from .models import PLN, Balance, Transaction, Wallet


def create_wallet(user) -> Wallet:
    """Nowe konto: portfel z saldem 0 PLN."""
    wallet = Wallet.objects.create(user=user)
    Balance.objects.create(wallet=wallet, currency=PLN)
    return wallet


def _lock_wallet(user) -> Wallet:
    # SELECT … FOR UPDATE na portfelu: dwie operacje tego samego użytkownika (np. z dwóch urządzeń)
    # wykonują się po kolei, druga widzi saldo po pierwszej (S11).
    return Wallet.objects.select_for_update().get(user=user)


def _locked_balance(wallet, currency) -> Balance:
    balance, _ = Balance.objects.select_for_update().get_or_create(wallet=wallet, currency=currency)
    return balance


def _apply(balance: Balance, delta: Decimal):
    balance.amount += delta
    balance.version += 1
    balance.save(update_fields=["amount", "version"])


def deposit(user, amount: Decimal, key) -> Transaction:
    """Zasilenie konta symulowanym przelewem (PLN, kurs 1,0000)."""
    assert transaction.get_connection().in_atomic_block
    wallet = _lock_wallet(user)
    _apply(_locked_balance(wallet, PLN), amount)
    wallet.save(update_fields=["updated_at"])
    return Transaction.objects.create(
        user=user, type=Transaction.DEPOSIT,
        source_currency=PLN, target_currency=PLN,
        source_amount=amount, target_amount=amount,
        rate=Decimal("1.0000"), rate_table=None,
        idempotency_key=key,
    )


def trade(user, side: str, currency: str, amount: Decimal, client_table_no: str, key,
          current: CurrentRates) -> Transaction:
    """Kupno (PLN → waluta, po ask) lub sprzedaż (waluta → PLN, po bid). `amount` = kwota w walucie obcej."""
    assert transaction.get_connection().in_atomic_block
    table = current.table

    if not is_tradeable(current):
        raise ApiError(503, "RATE_STALE", "Brak aktualnego kursu NBP — transakcja niewykonana, spróbuj później",
                       {"tableNo": table.table_no, "effectiveDate": table.effective_date.isoformat()})

    rate = table.rates.filter(code=currency).first()
    if rate is None:
        raise ApiError(422, "VALIDATION_ERROR", f"Waluta {currency} nie jest notowana w tabeli C",
                       {"fields": {"currency": ["Nieobsługiwana waluta"]}})

    unit_rate = rate.ask if side == Transaction.BUY else rate.bid
    if client_table_no != table.table_no:
        # Użytkownik potwierdził wycenę z innej tabeli — musi zobaczyć nową cenę (S16)
        raise ApiError(409, "RATE_CHANGED", "Kurs się zmienił — potwierdź nową wycenę", {
            "clientTableNo": client_table_no,
            "currentTableNo": table.table_no,
            "currency": currency,
            "rate": f"{unit_rate:.4f}",
        })

    pln_amount = round_money(amount * unit_rate)
    if pln_amount <= 0:
        raise ApiError(422, "VALIDATION_ERROR", "Kwota jest za mała (wartość w PLN poniżej 0,01)",
                       {"fields": {"amount": ["Za mała kwota"]}})

    if side == Transaction.BUY:
        source_currency, source_amount, target_currency, target_amount = PLN, pln_amount, currency, amount
    else:
        source_currency, source_amount, target_currency, target_amount = currency, amount, PLN, pln_amount

    wallet = _lock_wallet(user)
    source = _locked_balance(wallet, source_currency)
    target = _locked_balance(wallet, target_currency)
    if source.amount < source_amount:
        raise ApiError(422, "INSUFFICIENT_FUNDS", f"Niewystarczające saldo {source_currency}", {
            "currency": source_currency,
            "required": f"{source_amount:.2f}",
            "available": f"{source.amount:.2f}",
        })

    _apply(source, -source_amount)
    _apply(target, target_amount)
    wallet.save(update_fields=["updated_at"])
    return Transaction.objects.create(
        user=user, type=side,
        source_currency=source_currency, target_currency=target_currency,
        source_amount=source_amount, target_amount=target_amount,
        rate=unit_rate, rate_table=table,
        idempotency_key=key,
    )
