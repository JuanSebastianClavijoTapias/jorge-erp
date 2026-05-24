from django.urls import path
from . import views

app_name = 'purchases'

urlpatterns = [
    path('', views.list_gastos, name='list'),
]
