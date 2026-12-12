"""Idempotency-Key: ta sama intencja użytkownika wykonuje się na serwerze co najwyżej raz.

Zasada działania (PostgreSQL, poziom READ COMMITTED):
1. W tej samej transakcji DB, w której zmieniamy salda, wstawiamy wiersz (user, key) do `idempotency_keys`.
2. UNIQUE(user, key) sprawia, że równoległe żądanie z tym samym kluczem czeka na INSERT, aż pierwsze
   zakończy transakcję:
   - pierwsze zrobiło COMMIT  → drugie dostaje IntegrityError → zwracamy zapisaną odpowiedź (replay),
   - pierwsze zrobiło ROLLBACK → drugie wstawia klucz i wykonuje operację (nic wcześniej się nie zmieniło),
   - pierwsze trwa dłużej niż IDEMPOTENCY_LOCK_TIMEOUT_MS → drugie dostaje 409 IN_PROGRESS.
3. Błąd biznesowy (np. INSUFFICIENT_FUNDS) wycofuje całą transakcję razem z kluczem, więc
   GET /transactions/by-key/{key} zwraca 404 = „nic się nie zmieniło”.
"""
import hashlib
import json
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.db import IntegrityError, OperationalError, connection, transaction
from django.utils import timezone

from core.errors import ApiError

from .models import IdempotencyKey

LOCK_NOT_AVAILABLE = "55P03"  # SQLSTATE PostgreSQL: przekroczony lock_timeout


@dataclass
class IdempotentResult:
    status: int
    body: dict
    replayed: bool


def parse_key(request) -> uuid.UUID:
    raw = request.headers.get("Idempotency-Key")
    try:
        return uuid.UUID(raw)
    except (TypeError, ValueError):
        raise ApiError(400, "IDEMPOTENCY_KEY_MISSING", "Wymagany nagłówek Idempotency-Key (UUID)")


def payload_hash(payload: dict) -> str:
    """SHA-256 kanonicznego JSON-a (posortowane klucze) — ta sama treść zawsze daje ten sam skrót."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _replay(record: IdempotencyKey, phash: str) -> IdempotentResult:
    if record.payload_hash != phash:
        raise ApiError(422, "IDEMPOTENCY_KEY_REUSED", "Ten klucz idempotencji użyto już z inną treścią żądania")
    return IdempotentResult(200, record.response_body, replayed=True)


def find_replay(user, key, phash):
    """Szybka ścieżka dla ponowienia już zakończonej operacji (działa nawet przy niedostępnym NBP)."""
    record = IdempotencyKey.objects.filter(user=user, key=key).first()
    return _replay(record, phash) if record else None


def _set_lock_timeout(ms: int):
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            # SET LOCAL działa tylko do końca bieżącej transakcji / savepointu
            cursor.execute(f"SET LOCAL lock_timeout = {int(ms)}")


def execute(user, key, phash, operation) -> IdempotentResult:
    """Wykonuje `operation()` dokładnie raz dla (user, key). `operation` zwraca (Transaction, body)."""
    with transaction.atomic():
        try:
            with transaction.atomic():  # savepoint: błąd INSERT-u nie psuje zewnętrznej transakcji
                _set_lock_timeout(settings.IDEMPOTENCY_LOCK_TIMEOUT_MS)
                record = IdempotencyKey.objects.create(
                    user=user, key=key, payload_hash=phash,
                    expires_at=timezone.now() + settings.IDEMPOTENCY_KEY_TTL,
                )
                _set_lock_timeout(0)  # 0 = bez limitu; blokady sald czekają normalnie
        except IntegrityError:
            # Klucz zapisało (i zatwierdziło) inne żądanie — zwracamy jego wynik
            return _replay(IdempotencyKey.objects.get(user=user, key=key), phash)
        except OperationalError as exc:
            if getattr(exc.__cause__, "sqlstate", None) == LOCK_NOT_AVAILABLE:
                raise ApiError(409, "IN_PROGRESS", "To samo żądanie jest właśnie przetwarzane",
                               headers={"Retry-After": "1"})
            raise

        tx, body = operation()  # zmiana sald + zapis transakcji (ta sama transakcja DB)

        record.transaction = tx
        record.response_code = 201
        record.response_body = body
        record.save(update_fields=["transaction", "response_code", "response_body"])
    # tutaj COMMIT już nastąpił: salda, transakcja i klucz zapisane razem albo wcale
    return IdempotentResult(201, body, replayed=False)
