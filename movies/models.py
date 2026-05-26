from django.conf import settings
from django.db import models


class MovieSearchEvent(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='movie_search_events',
    )
    query = models.CharField(max_length=180)
    normalized_query = models.CharField(max_length=180, db_index=True)
    genres = models.JSONField(default=list, blank=True)
    results_count = models.PositiveIntegerField(default=0)
    source = models.CharField(max_length=30, default='tmdb')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['normalized_query', '-created_at']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return self.query
