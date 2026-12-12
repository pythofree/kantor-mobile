from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "created_at", "is_staff")
    search_fields = ("email",)
    exclude = ("password",)
