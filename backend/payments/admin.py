from django.contrib import admin
from .models import EsewaAttempt


@admin.register(EsewaAttempt)
class EsewaAttemptAdmin(admin.ModelAdmin):
    list_display = ('transaction_uuid', 'booking', 'amount', 'status', 'reference', 'created_at')
    list_filter = ('status',)
    search_fields = ('transaction_uuid', 'reference', 'booking__id')
    readonly_fields = ('booking', 'transaction_uuid', 'amount', 'product_code', 'status', 'reference', 'created_at', 'updated_at')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False
