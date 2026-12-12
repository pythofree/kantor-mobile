from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import ApiError
from wallet.services import create_wallet

from .models import User
from .serializers import CredentialsSerializer, UserSerializer


class RegisterView(APIView):
    """POST /auth/register — konto + pusty portfel (saldo PLN = 0) w jednej transakcji DB."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = CredentialsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        email = data.validated_data["email"]
        try:
            with transaction.atomic():
                user = User.objects.create_user(email=email, password=data.validated_data["password"])
                create_wallet(user)
        except IntegrityError:
            # UNIQUE(email) — chroni także przed dwiema równoległymi rejestracjami
            raise ApiError(409, "EMAIL_TAKEN", "Konto z tym adresem e-mail już istnieje")
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
