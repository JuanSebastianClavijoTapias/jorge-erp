from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('kpis/', views.kpis_overview, name='kpis'),
]
