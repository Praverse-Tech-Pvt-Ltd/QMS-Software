from django.contrib import admin

from .models import AiOutputRecord, AiReview


class ReadOnlyAdmin(admin.ModelAdmin):
    """Evidence records are viewable only: no add, change or delete."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AiOutputRecord)
class AiOutputRecordAdmin(ReadOnlyAdmin):
    list_display = ['feature', 'model', 'prompt_version', 'outcome',
                    'user', 'site', 'created_at']
    list_filter = ['feature', 'outcome', 'site']
    search_fields = ['feature', 'model', 'input', 'output']


@admin.register(AiReview)
class AiReviewAdmin(ReadOnlyAdmin):
    list_display = ['output_record', 'decision', 'reviewer', 'created_at']
    list_filter = ['decision']
