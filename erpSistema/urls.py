"""
URL configuration for erpSistema project.
"""
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/',  auth_views.LoginView.as_view(),  name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Core ERP modules
    path('', include('monitoring.urls')),
    path('produccion/', include('production.urls')),
    path('productos/', include('products.urls')),
    path('inventario/', include('inventory.urls')),
    path('finanzas/', include('finance.urls')),
    path('gastos/', include('purchases.urls')),
    path('proveedores/', include('suppliers.urls')),
    path('ventas/', include('sales.urls')),
    path('rrhh/', include('hr.urls')),
    path('reportes/', include('reports.urls')),
]
