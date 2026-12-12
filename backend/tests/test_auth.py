"""FR-01, FR-02, NFR-08, NFR-09."""
import pytest

from accounts.models import User

pytestmark = pytest.mark.django_db


def test_register_creates_user_with_empty_wallet(api):
    r = api.post("/api/v1/auth/register", {"email": "Ala@Example.com", "password": "bezpieczne1"}, format="json")
    assert r.status_code == 201
    assert r.json()["email"] == "ala@example.com"
    user = User.objects.get(email="ala@example.com")
    assert user.password.startswith("pbkdf2_sha256$")  # hash, nie jawne hasło
    assert [(b.currency, str(b.amount)) for b in user.wallet.balances.all()] == [("PLN", "0.00")]


def test_register_duplicate_email_returns_409(api, user):
    r = api.post("/api/v1/auth/register", {"email": "JAN@example.com", "password": "bezpieczne1"}, format="json")
    assert r.status_code == 409
    assert r.json()["code"] == "EMAIL_TAKEN"


@pytest.mark.parametrize("payload", [
    {"email": "x@example.com", "password": "krotkie"},
    {"email": "nie-email", "password": "bezpieczne1"},
    {"password": "bezpieczne1"},
])
def test_register_validation_422(api, payload):
    r = api.post("/api/v1/auth/register", payload, format="json")
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "VALIDATION_ERROR" and "message" in body and "details" in body


def test_login_and_refresh(api, user):
    r = api.post("/api/v1/auth/login", {"email": "jan@example.com", "password": "tajne-haslo-123"}, format="json")
    assert r.status_code == 200
    tokens = r.json()
    assert tokens.keys() >= {"access", "refresh"}

    r = api.post("/api/v1/auth/refresh", {"refresh": tokens["refresh"]}, format="json")
    assert r.status_code == 200
    assert r.json().keys() >= {"access", "refresh"}

    api.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api.get("/api/v1/wallet").status_code == 200


def test_login_wrong_password_401(api, user):
    r = api.post("/api/v1/auth/login", {"email": "jan@example.com", "password": "zle-haslo-000"}, format="json")
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHORIZED"


def test_refresh_with_garbage_401(api):
    r = api.post("/api/v1/auth/refresh", {"refresh": "smieci"}, format="json")
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize("path", ["/api/v1/wallet", "/api/v1/rates", "/api/v1/transactions"])
def test_endpoints_require_token(api, path):
    r = api.get(path)
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHORIZED"


def test_unknown_url_returns_json_404(api):
    r = api.get("/api/v1/nie-ma-takiego")
    assert r.status_code == 404
    assert r.json()["code"] == "NOT_FOUND"
