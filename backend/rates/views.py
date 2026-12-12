import re

from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import ApiError

from .services import get_current_rates, get_history

CODE_RE = re.compile(r"^[A-Z]{3}$")


class RatesView(APIView):
    """GET /rates — aktualna tabela C (bid/ask)."""

    def get(self, request):
        current = get_current_rates()
        table = current.table
        return Response({
            "tableNo": table.table_no,
            "effectiveDate": table.effective_date.isoformat(),
            "fetchedAt": timezone.localtime(table.fetched_at).isoformat(),
            "sourceStale": current.stale,
            "rates": [
                {"code": r.code, "currency": r.currency_name, "bid": f"{r.bid:.4f}", "ask": f"{r.ask:.4f}"}
                for r in table.rates.order_by("code")
            ],
        })


class HistoryQuery(serializers.Serializer):
    days = serializers.IntegerField(min_value=1, max_value=93, default=30)


class RateHistoryView(APIView):
    """GET /rates/{code}/history?days=30 — kursy średnie z tabeli A."""

    def get(self, request, code):
        if not CODE_RE.fullmatch(code):
            raise ApiError(404, "NOT_FOUND", "Niepoprawny kod waluty")
        query = HistoryQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        points = get_history(code, query.validated_data["days"])
        return Response({
            "code": code,
            "points": [{"effectiveDate": d, "mid": f"{mid:.4f}"} for d, mid in points],
        })
