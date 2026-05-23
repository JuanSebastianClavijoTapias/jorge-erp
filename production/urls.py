from django.urls import path
from . import views

app_name = 'production'

urlpatterns = [
    path('ordenes/', views.orders_list, name='orders_list'),
]
