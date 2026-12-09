from django.contrib import admin

from apps.progress.models import LessonProgress


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "direction_slug", "lesson_slug", "completed_at")
    list_filter = ("direction_slug",)
    search_fields = ("user__email", "direction_slug", "lesson_slug")
    readonly_fields = ("completed_at",)