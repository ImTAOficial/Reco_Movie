from django.urls import path

from . import views


app_name = 'movies'

urlpatterns = [
    path('', views.catalog, name='catalog'),
    path('buscar/', views.search, name='search'),
    path('genero/<int:genre_id>/', views.genre, name='genre'),
    path('<int:movie_id>/', views.detail, name='detail'),
]
