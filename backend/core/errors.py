"""Jednolity format błędów API: {"code": ..., "message": ..., "details": {...}}."""
import logging

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Błąd biznesowy z kodem z kontraktu (components.schemas.Error.code)."""

    def __init__(self, http_status, code, message, details=None, headers=None):
        super().__init__(message)
        self.http_status = http_status
        self.code = code
        self.message = message
        self.details = details or {}
        self.headers = headers or {}


def error_response(http_status, code, message, details=None, headers=None):
    return Response({"code": code, "message": message, "details": details or {}}, status=http_status, headers=headers)


def exception_handler(exc, context):
    if isinstance(exc, ApiError):
        return error_response(exc.http_status, exc.code, exc.message, exc.details, exc.headers)

    if isinstance(exc, exceptions.ValidationError):
        # Kontrakt: błędy walidacji danych = 422 (a nie domyślne 400 DRF)
        return error_response(422, "VALIDATION_ERROR", "Niepoprawne dane żądania", {"fields": exc.detail})

    if isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        # obejmuje też InvalidToken z SimpleJWT (podklasa AuthenticationFailed)
        return error_response(401, "UNAUTHORIZED", "Wymagane poprawne uwierzytelnienie",
                              headers={"WWW-Authenticate": 'Bearer realm="api"'})

    if isinstance(exc, exceptions.PermissionDenied):
        return error_response(403, "FORBIDDEN", "Brak uprawnień")

    if isinstance(exc, (Http404, exceptions.NotFound)):
        return error_response(404, "NOT_FOUND", "Nie znaleziono zasobu")

    if isinstance(exc, exceptions.ParseError):
        return error_response(400, "VALIDATION_ERROR", "Niepoprawny JSON w treści żądania")

    response = drf_exception_handler(exc, context)
    if response is not None:  # np. 405 Method Not Allowed, 415 Unsupported Media Type
        code = "VALIDATION_ERROR" if response.status_code < 500 else "INTERNAL"
        return error_response(response.status_code, code, str(getattr(exc, "detail", exc)))

    # Nieobsłużony wyjątek: logujemy szczegóły, klient dostaje ogólny błąd (bez stack trace)
    logger.exception("Nieobsłużony błąd w %s", context.get("view"))
    return error_response(status.HTTP_500_INTERNAL_SERVER_ERROR, "INTERNAL", "Błąd wewnętrzny serwera")
