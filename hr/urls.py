from django.urls import path
from . import views

app_name = 'hr'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('rendimiento/', views.performance, name='performance'),
]
