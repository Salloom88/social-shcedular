from django.contrib import admin

from .forms import GatewayCredentialAdminForm
from .models import GatewayCredential, Payment, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "currency", "price_monthly", "price_yearly", "max_workspaces", "max_members", "is_active", "is_default")
    list_filter = ("is_active", "is_default", "is_public", "currency")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("organization", "plan", "status", "billing_cycle", "gateway", "current_period_end")
    list_filter = ("status", "billing_cycle", "gateway", "plan")
    search_fields = ("organization__name",)
    readonly_fields = ("id", "created_at", "updated_at")
    autocomplete_fields = ("organization", "plan")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("organization", "plan", "gateway", "status", "amount", "currency", "created_at")
    list_filter = ("status", "gateway", "billing_cycle")
    search_fields = ("organization__name", "gateway_reference")
    readonly_fields = ("id", "created_at", "paid_at", "raw_payload")
    autocomplete_fields = ("organization", "plan", "subscription")


@admin.register(GatewayCredential)
class GatewayCredentialAdmin(admin.ModelAdmin):
    form = GatewayCredentialAdminForm
    list_display = ("gateway", "is_enabled", "is_sandbox", "updated_at")
    readonly_fields = ("updated_at", "updated_by")

    # Secrets are decrypted on this change page, same reasoning as
    # apps.credentials.admin.PlatformCredentialAdmin — restrict to superusers.
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
