"""
Django settings for erpSistema project.
Sistema ERP Jorge - Django + PostgreSQL.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'django-insecure-msolnjvwg7)0(a1b@a(=-yx47g^=v(yzj-o0z7vu!n^nh@(#)8'

DEBUG = True

ALLOWED_HOSTS = ['*']

# ===========================================================================
# Application definition
# ===========================================================================
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party packages (optional, graceful fallback if not installed)
    # 'channels',
    # 'rest_framework',

    # Modular ERP Local Apps
    'users.apps.UsersConfig',
    'products.apps.ProductsConfig',
    'production.apps.ProductionConfig',
    'monitoring.apps.MonitoringConfig',
    'inventory.apps.InventoryConfig',
    'finance.apps.FinanceConfig',
    'purchases.apps.PurchasesConfig',
    'suppliers.apps.SuppliersConfig',
    'sales.apps.SalesConfig',
    'hr.apps.HrConfig',
    'reports.apps.ReportsConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'erpSistema.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# ===========================================================================
# WSGI Configuration
# ===========================================================================
WSGI_APPLICATION = 'erpSistema.wsgi.application'

# ===========================================================================
# Database — PostgreSQL
# Ajusta NAME, USER y PASSWORD según tu instalación local de PostgreSQL.
# ===========================================================================
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'jorge_erp_db',
        'USER': 'postgres',
        'PASSWORD': 'postgres',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}

# ===========================================================================
# Authentication Configuration
# ===========================================================================
AUTH_USER_MODEL = 'users.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ===========================================================================
# Internationalization
# ===========================================================================
LANGUAGE_CODE = 'es-co'
TIME_ZONE = 'America/Bogota'
USE_I18N = True
USE_TZ = True

# ===========================================================================
# Static files (CSS, JavaScript, Images)
# ===========================================================================
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ===========================================================================
# Autenticación
# ===========================================================================
LOGIN_URL          = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/login/'

# ===========================================================================
# Caché — memoria local del proceso (sin dependencias externas)
# ===========================================================================
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'jorge-erp-cache',
    }
}
