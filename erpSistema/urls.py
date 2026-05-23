"""
URL configuration for erpSistema project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('monitoring.urls')),
    path('produccion/', include('production.urls')),
    path('productos/', include('products.urls')),
]
