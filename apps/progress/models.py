from django.conf import settings
from django.db import models


class LessonProgress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
    )
    direction_slug = models.SlugField(max_length=100)
    lesson_slug = models.SlugField(max_length=100)
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "direction_slug", "lesson_slug"],
                name="progress_user_direction_lesson_unique",
            )
        ]
        indexes = [
            models.Index(fields=["user", "direction_slug"]),
        ]
        ordering = ["-completed_at"]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.direction_slug}/{self.lesson_slug}"