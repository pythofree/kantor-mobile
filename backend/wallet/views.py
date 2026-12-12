from django.utils import timezone
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import ApiError
from rates.services import get_current_rates

from . import idempotency, services
from .models import IdempotencyKey, Transaction
from .serializers import (DepositRequestSerializer, TradeRequestSerializer, TransactionSerializer, balances_data,
                          trade_result)


def idempotent_response(result: idempotency.IdempotentResult) -> Response:
    headers = {"Idempotent-Replayed": "true"} if result.replayed else None
    return Response(result.body, status=result.status, headers=headers)


class WalletView(APIView):
    """GET /wallet — salda wyłącznie zalogowanego użytkownika (request.user)."""

    def get(self, request):
        return Response({"balances": balances_data(request.user.wallet), "serverTime": timezone.localtime().isoformat()})


class DepositView(APIView):
    """POST /wallet/deposits — zasilenie konta symulowanym przelewem (idempotentne)."""

    def post(self, request):
        key = idempotency.parse_key(request)
        data = DepositRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        amount = data.validated_data["amount"]
        phash = idempotency.payload_hash({"op": "deposit", "amount": str(amount)})

        def operation():
            tx = services.deposit(request.user, amount, key)
            return tx, trade_result(tx)

        result = idempotency.find_replay(request.user, key, phash) or \
            idempotency.execute(request.user, key, phash, operation)
        return idempotent_response(result)


class TransactionPagination(PageNumberPagination):
    page_size = 20

    def get_paginated_response(self, data):
        return Response({"results": data, "next": self.get_next_link()})


class TransactionsView(APIView):
    def get(self, request):
        """GET /transactions?page=1 — historia transakcji, od najnowszej."""
        paginator = TransactionPagination()
        qs = Transaction.objects.filter(user=request.user).order_by("-created_at", "-id")
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(TransactionSerializer(page, many=True).data)

    def post(self, request):
        """POST /transactions — kupno/sprzedaż (idempotentne)."""
        key = idempotency.parse_key(request)
        data = TradeRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        phash = idempotency.payload_hash({
            "op": "trade", "side": v["side"], "currency": v["currency"],
            "amount": str(v["amount"]), "rateTableNo": v["rateTableNo"],
        })

        # 1) Ponowienie zakończonej operacji → zapisany wynik, nawet jeśli kurs się już zmienił
        replay = idempotency.find_replay(request.user, key, phash)
        if replay:
            return idempotent_response(replay)

        # 2) Kurs pobieramy PRZED otwarciem transakcji DB — wywołanie NBP nie trzyma blokad sald
        current = get_current_rates()

        def operation():
            tx = services.trade(request.user, v["side"], v["currency"], v["amount"], v["rateTableNo"], key, current)
            return tx, trade_result(tx)

        return idempotent_response(idempotency.execute(request.user, key, phash, operation))


class TransactionByKeyView(APIView):
    """GET /transactions/by-key/{key} — autorytatywny wynik operacji po utraconej odpowiedzi."""

    def get(self, request, key):
        record = IdempotencyKey.objects.filter(user=request.user, key=key, response_body__isnull=False).first()
        if record:
            return Response(record.response_body)
        # Klucz mógł zostać już usunięty (po 24 h) — transakcja nadal pamięta swój klucz
        tx = Transaction.objects.filter(user=request.user, idempotency_key=key).first()
        if tx:
            return Response(trade_result(tx))
        raise ApiError(404, "NOT_FOUND", "Serwer nie zna operacji o tym kluczu — nic nie zostało zmienione")
