import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from rates.models import RateTable

PLN = "PLN"


class Wallet(models.Model):
    """Jeden portfel na użytkownika. Blokada tego wiersza serializuje operacje na saldach użytkownika."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "wallets"


class Balance(models.Model):
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="balances")
    currency = models.CharField(max_length=3)
    amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    version = models.PositiveIntegerField(default=0)  # znacznik wersji (version stamp), +1 przy każdej zmianie

    class Meta:
        db_table = "balances"
        constraints = [
            models.UniqueConstraint(fields=["wallet", "currency"], name="uniq_balance_wallet_currency"),
            # Ostatnia linia obrony: nawet błąd w kodzie nie zapisze ujemnego salda
            models.CheckConstraint(condition=Q(amount__gte=0), name="balance_amount_non_negative"),
        ]


class Transaction(models.Model):
    BUY, SELL, DEPOSIT = "BUY", "SELL", "DEPOSIT"
    TYPES = [(BUY, BUY), (SELL, SELL), (DEPOSIT, DEPOSIT)]
    COMPLETED, REJECTED = "COMPLETED", "REJECTED"
    STATUSES = [(COMPLETED, COMPLETED), (REJECTED, REJECTED)]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="transactions")
    type = models.CharField(max_length=7, choices=TYPES)
    source_currency = models.CharField(max_length=3)
    target_currency = models.CharField(max_length=3)
    source_amount = models.DecimalField(max_digits=18, decimal_places=2)
    target_amount = models.DecimalField(max_digits=18, decimal_places=2)
    # Kurs zapisany na stałe — późniejsza zmiana tabel NBP nie zmienia historii
    rate = models.DecimalField(max_digits=12, decimal_places=4)
    rate_table = models.ForeignKey(
        RateTable, on_delete=models.PROTECT, null=True, blank=True, db_column="rate_table_no"
    )  # NULL dla DEPOSIT
    status = models.CharField(max_length=9, choices=STATUSES, default=COMPLETED)
    idempotency_key = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "transactions"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["user", "idempotency_key"], name="uniq_transaction_user_key"),
            models.CheckConstraint(condition=Q(source_amount__gt=0), name="transaction_source_amount_positive"),
            models.CheckConstraint(condition=Q(target_amount__gt=0), name="transaction_target_amount_positive"),
        ]


class IdempotencyKey(models.Model):
    """Klucz idempotencji + zapisana odpowiedź (tabela `idempotency_keys` w ERD)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="idempotency_keys")
    key = models.UUIDField()
    payload_hash = models.CharField(max_length=64)  # SHA-256 treści żądania
    transaction = models.ForeignKey(Transaction, on_delete=models.SET_NULL, null=True, blank=True)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "idempotency_keys"
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="uniq_idempotency_user_key")]
