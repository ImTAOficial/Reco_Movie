from django.urls import path

from . import views


app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/recomendaciones/', views.recommendations_api, name='recommendations_api'),
    path('dashboard/modelos/', views.model_dashboard_api, name='model_dashboard_api'),
    path('productos/', views.products, name='products'),
    path('usuarios/', views.users_list, name='users_list'),
    path('usuarios/nuevo/', views.user_create, name='user_create'),
    path('usuarios/<int:user_id>/editar/', views.user_update, name='user_update'),
    path('usuarios/<int:user_id>/eliminar/', views.user_delete, name='user_delete'),
    path('logout/', views.logout_view, name='logout'),
]
