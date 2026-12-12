"""Klient API NBP (https://api.nbp.pl). Jedyne miejsce w systemie, które łączy się z NBP."""
from datetime import date
from decimal import Decimal

import requests
from django.conf import settings


class NbpUnavailable(Exception):
    """NBP nie odpowiedziało w czasie, zwróciło błąd 5xx albo niepoprawne dane."""


class NbpNotFound(Exception):
    """NBP zwróciło 404 — brak danych (nieznana waluta albo brak notowań w zakresie dat)."""


class NbpClient:
    def _get(self, path):
        url = settings.NBP_API_URL.rstrip("/") + path
        try:
            response = requests.get(
                url,
                params={"format": "json"},
                headers={"Accept": "application/json"},
                timeout=settings.NBP_TIMEOUT_SECONDS,  # bez timeoutu żądanie mogłoby wisieć bez końca
            )
        except requests.RequestException as exc:  # timeout, brak połączenia, błąd DNS/TLS
            raise NbpUnavailable(str(exc)) from exc
        if response.status_code == 404:
            raise NbpNotFound(path)
        if response.status_code != 200:
            raise NbpUnavailable(f"HTTP {response.status_code}")
        try:
            # parse_float=Decimal: kursy nigdy nie przechodzą przez float
            return response.json(parse_float=Decimal)
        except ValueError as exc:
            raise NbpUnavailable("Niepoprawny JSON") from exc

    def fetch_table_c(self):
        """Aktualna tabela C: {'table','no','tradingDate','effectiveDate','rates':[{currency,code,bid,ask}]}."""
        data = self._get("/exchangerates/tables/C/")
        try:
            return data[0]
        except (IndexError, KeyError, TypeError) as exc:
            raise NbpUnavailable("Nieoczekiwany format tabeli C") from exc

    def fetch_history_a(self, code: str, start: date, end: date):
        """Notowania kursu średniego: {'currency','code','rates':[{no,effectiveDate,mid}]}. Zakres max 93 dni."""
        return self._get(f"/exchangerates/rates/A/{code}/{start.isoformat()}/{end.isoformat()}/")


nbp = NbpClient()
