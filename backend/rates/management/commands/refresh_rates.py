from django.core.management.base import BaseCommand, CommandError

from rates.nbp_client import NbpUnavailable
from rates.services import refresh_table_c


class Command(BaseCommand):
    help = "Pobiera aktualną tabelę C z NBP (do uruchamiania z crona co ≤ 15 min)."

    def handle(self, *args, **options):
        try:
            table = refresh_table_c()
        except NbpUnavailable as exc:
            raise CommandError(f"NBP niedostępne: {exc}")
        self.stdout.write(self.style.SUCCESS(f"Tabela {table.table_no} z {table.effective_date}"))
