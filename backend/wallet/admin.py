from django.contrib import admin

from .models import Balance, IdempotencyKey, Transaction, Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("user", "updated_at")


@admin.register(Balance)
class BalanceAdmin(admin.ModelAdmin):
    list_display = ("wallet", "currency", "amount", "version")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "type", "source_currency", "source_amount",
                    "target_currency", "target_amount", "rate", "rate_table", "idempotency_key")
    list_filter = ("type",)


@admin.register(IdempotencyKey)
class IdempotencyKeyAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "key", "response_code", "expires_at")
