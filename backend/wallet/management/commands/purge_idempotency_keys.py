from django.core.management.base import BaseCommand
from django.utils import timezone

from wallet.models import IdempotencyKey


class Command(BaseCommand):
    help = "Usuwa klucze idempotencji starsze niż 24 h (zadanie okresowe)."

    def handle(self, *args, **options):
        deleted, _ = IdempotencyKey.objects.filter(expires_at__lt=timezone.now()).delete()
        self.stdout.write(self.style.SUCCESS(f"Usunięto {deleted} kluczy"))
