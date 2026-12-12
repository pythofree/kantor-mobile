from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts.views import RegisterView
from rates.views import RateHistoryView, RatesView
from wallet.views import DepositView, TransactionByKeyView, TransactionsView, WalletView

api_v1 = [
    path("auth/register", RegisterView.as_view()),
    path("auth/login", TokenObtainPairView.as_view()),
    path("auth/refresh", TokenRefreshView.as_view()),
    path("rates", RatesView.as_view()),
    path("rates/<str:code>/history", RateHistoryView.as_view()),
    path("wallet", WalletView.as_view()),
    path("wallet/deposits", DepositView.as_view()),
    path("transactions", TransactionsView.as_view()),
    path("transactions/by-key/<uuid:key>", TransactionByKeyView.as_view()),
]

urlpatterns = [
    path("api/v1/", include(api_v1)),
    path("admin/", admin.site.urls),
]


def not_found(request, exception=None):
    """Nieznany adres też zwraca błąd w formacie API (a nie stronę HTML)."""
    return JsonResponse({"code": "NOT_FOUND", "message": "Nie znaleziono zasobu", "details": {}}, status=404)


handler404 = not_found
