from django.db import models


class RateTable(models.Model):
    """Kopia tabeli kursów NBP (tabela `rate_tables` w ERD)."""

    TYPE_A = "A"  # kursy średnie (mid) — archiwum / wykres
    TYPE_C = "C"  # kursy kupna (bid) i sprzedaży (ask) — wycena transakcji
    TYPES = [(TYPE_A, "A"), (TYPE_C, "C")]

    table_no = models.CharField(primary_key=True, max_length=32)  # np. 238/C/NBP/2026
    table_type = models.CharField(max_length=1, choices=TYPES)
    effective_date = models.DateField()  # data publikacji
    trading_date = models.DateField(null=True, blank=True)  # tylko tabela C
    fetched_at = models.DateTimeField()  # kiedy serwer ostatnio potwierdził tę tabelę w NBP

    class Meta:
        db_table = "rate_tables"
        indexes = [models.Index(fields=["table_type", "-effective_date"])]

    def __str__(self):
        return self.table_no


class Rate(models.Model):
    """Kurs jednej waluty w danej tabeli (tabela `rates` w ERD)."""

    table = models.ForeignKey(RateTable, on_delete=models.CASCADE, related_name="rates", db_column="table_no")
    code = models.CharField(max_length=3)
    currency_name = models.CharField(max_length=100)
    bid = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    ask = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    mid = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)

    class Meta:
        db_table = "rates"
        constraints = [models.UniqueConstraint(fields=["table", "code"], name="uniq_rate_table_code")]

    def __str__(self):
        return f"{self.table_id} {self.code}"
