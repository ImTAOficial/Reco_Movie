from django.apps import AppConfig


class RecommenderKnnConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'recommender_knn'
    verbose_name = 'KNN con similitud coseno'

