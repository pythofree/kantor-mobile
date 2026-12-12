import re
from decimal import Decimal

from rest_framework import serializers

from core.money import CENT

from .models import PLN, Transaction

MONEY_RE = re.compile(r"^\d{1,12}(\.\d{1,2})?$")
DEPOSIT_MIN, DEPOSIT_MAX = Decimal("1.00"), Decimal("100000.00")


class MoneyField(serializers.Field):
    """Kwota jako tekst '123' / '123.45' (kontrakt API). Liczby JSON są odrzucane — w JSON byłyby floatem."""

    default_error_messages = {"invalid": "Kwota musi być tekstem w formacie 123 lub 123.45"}

    def to_internal_value(self, data):
        if not isinstance(data, str) or not MONEY_RE.fullmatch(data):
            self.fail("invalid")
        return Decimal(data).quantize(CENT)

    def to_representation(self, value):
        return f"{value:.2f}"


# --- wejście ---

class DepositRequestSerializer(serializers.Serializer):
    amount = MoneyField()

    def validate_amount(self, value):
        if not DEPOSIT_MIN <= value <= DEPOSIT_MAX:
            raise serializers.ValidationError("Kwota zasilenia musi wynosić od 1 do 100 000 PLN")
        return value


class TradeRequestSerializer(serializers.Serializer):
    side = serializers.ChoiceField(choices=[Transaction.BUY, Transaction.SELL])
    currency = serializers.RegexField(r"^[A-Z]{3}\Z")
    amount = MoneyField()
    rateTableNo = serializers.CharField(max_length=32)

    def validate_currency(self, value):
        if value == PLN:
            raise serializers.ValidationError("Waluta obca nie może być PLN")
        return value

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Kwota musi być większa od zera")
        return value


# --- wyjście (nazwy pól jak w api/openapi.yaml) ---

class BalanceSerializer(serializers.Serializer):
    currency = serializers.CharField()
    amount = serializers.DecimalField(max_digits=18, decimal_places=2)
    version = serializers.IntegerField()


class TransactionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    type = serializers.CharField()
    sourceCurrency = serializers.CharField(source="source_currency")
    targetCurrency = serializers.CharField(source="target_currency")
    sourceAmount = serializers.DecimalField(source="source_amount", max_digits=18, decimal_places=2)
    targetAmount = serializers.DecimalField(source="target_amount", max_digits=18, decimal_places=2)
    rate = serializers.DecimalField(max_digits=12, decimal_places=4)
    rateTableNo = serializers.CharField(source="rate_table_id", allow_null=True)
    status = serializers.CharField()
    idempotencyKey = serializers.UUIDField(source="idempotency_key")
    createdAt = serializers.DateTimeField(source="created_at")


def balances_data(wallet):
    return BalanceSerializer(wallet.balances.order_by("currency"), many=True).data


def trade_result(tx: Transaction) -> dict:
    """Ciało TradeResult: transakcja + salda po operacji. Zapisywane też jako odpowiedź do replay."""
    return {
        "transaction": TransactionSerializer(tx).data,
        "balances": balances_data(tx.user.wallet),
    }
