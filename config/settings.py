"""
Django settings for config project.
"""

from pathlib import Path
import os

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() in ('1', 'true', 'yes')

if not SECRET_KEY:
    if not DEBUG:
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured(
            'DJANGO_SECRET_KEY is not set. Set it in the server environment '
            '(cPanel > Setup Python App > Environment variables).'
        )
    SECRET_KEY = 'django-insecure-local-dev-only'


def _env_list(key, default):
    raw = os.environ.get(key, '')
    if raw.strip():
        return [item.strip() for item in raw.split(',') if item.strip()]
    return default


DEFAULT_ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
    'ezygrocery.com',
    'www.ezygrocery.com',
    'api.ezygrocery.com',
    'www.api.ezygrocery.com',
    '195.35.45.104',
]
ALLOWED_HOSTS = _env_list('DJANGO_ALLOWED_HOSTS', DEFAULT_ALLOWED_HOSTS)

FRONTEND_URL = os.environ.get('FRONTEND_URL', 'https://ezygrocery.com').rstrip('/')
API_BASE_URL = os.environ.get('API_BASE_URL', 'https://api.ezygrocery.com').rstrip('/')
# Which frontend notification links point to: 'spa' (React at FRONTEND_URL) or 'django' templates.
NOTIFICATION_LINK_TARGET = os.environ.get('NOTIFICATION_LINK_TARGET', 'spa')

# Serve uploaded media through Django on cPanel (set False if using CDN/object storage).
SERVE_MEDIA = os.environ.get(
    'DJANGO_SERVE_MEDIA',
    'false' if DEBUG else 'true',
).lower() in ('1', 'true', 'yes')

# Application definition
INSTALLED_APPS = [
    'daphne',
    'unfold',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    'django.contrib.sitemaps',
    
    # Third-party
    'rest_framework',
    'django_filters',
    'corsheaders',
    'drf_spectacular',
    'channels',

    # App
    'ezygrocery',
]

SITE_ID = 1

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            BASE_DIR / 'ezygrocery' / 'templates',
            BASE_DIR / 'templates',
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'ezygrocery.context_processors.store_settings',
                'ezygrocery.context_processors.cart_items',
                'ezygrocery.context_processors.categories_processor',
                'ezygrocery.context_processors.trending_searches',
                'ezygrocery.context_processors.promotions_processor',
                'ezygrocery.context_processors.special_offers_processor',
                'ezygrocery.context_processors.coupons_processor',
                'ezygrocery.context_processors.get_new_orders_badge',
                'ezygrocery.context_processors.pinned_moholla',
                'ezygrocery.context_processors.unread_notifications',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

CHANNEL_LAYERS = (
    {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {'hosts': [os.environ['REDIS_URL']]},
        },
    }
    if os.environ.get('REDIS_URL')
    else {
        'default': {
            'BACKEND': 'channels.layers.InMemoryChannelLayer',
        },
    }
)

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_USER_MODEL = 'ezygrocery.User'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Dhaka'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

# WhiteNoise configuration for static files
# Django 5.1+ ignores STATICFILES_STORAGE; STORAGES is the setting that works.
# Compressed (not Manifest) so a template referencing a missing file can't 500 the page.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}

# Media files (User uploads)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Create media directory if not exists
MEDIA_DIR = BASE_DIR / 'media'
if not MEDIA_DIR.exists():
    MEDIA_DIR.mkdir()

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Email settings
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Session settings
SESSION_COOKIE_AGE = 86400 * 30  # 30 days
SESSION_SAVE_EVERY_REQUEST = True

# CSRF settings
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'

# Reverse proxy (cPanel / nginx) — required for correct HTTPS detection.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True

# Security settings (Production)
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'level': 'ERROR',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'django.log',
        },
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
        'ezygrocery': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# Create logs directory if not exists
LOGS_DIR = BASE_DIR / 'logs'
if not LOGS_DIR.exists():
    LOGS_DIR.mkdir()

# ==================== UNFOLD ADMIN CONFIGURATION ====================
from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

def admin_changelist(app_label, model_name):
    """Helper function to generate admin changelist URL"""
    return lambda request: reverse_lazy(f"admin:{app_label}_{model_name}_changelist")

UNFOLD = {
    "SITE_TITLE": "কাছের দোকান Admin Panel",
    "SITE_HEADER": "কাছের দোকান Administration",
    "SITE_URL": "/",
    "SITE_SYMBOL": "speed",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    
    "COLORS": {
        "primary": {
            "50": "239 249 254",
            "100": "220 242 251",
            "200": "186 230 248",
            "300": "135 206 235",
            "400": "58 144 196",
            "500": "26 77 109",
            "600": "21 62 87",
            "700": "16 47 66",
            "800": "13 45 69",
            "900": "10 36 55",
            "950": "8 29 44",
        },
        "font": {
            "subtle-light": "148 163 184",
            "default-light": "30 41 59",
            "subtle-dark": "148 163 184",
            "default-dark": "226 232 240",
        },
    },
    
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": _("📊 ড্যাশবোর্ড"),
                "separator": True,
                "items": [
                    {
                        "title": _("ড্যাশবোর্ড"),
                        "icon": "dashboard",
                        "link": "/admin/",
                    },
                    {
                        "title": _("সাইট দেখুন"),
                        "icon": "visibility",
                        "link": "/",
                    },
                ],
            },
            {
                "title": _("� নোটািফিকেশন"),
                "separator": True,
                "items": [
                    {
                        "title": _("নোটিফিকেশন সমূহ"),
                        "icon": "notifications",
                        "link": admin_changelist("ezygrocery", "notification"),
                        "badge": lambda request: Notification.objects.filter(
                            recipient=request.user,
                            is_read=False
                        ).count() if hasattr(request, 'user') and request.user.is_authenticated else 0,
                    },
                ],
            },
            {
                "title": _("📍 স্থান ও দোকান"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("মহল্লা সমূহ"),
                        "icon": "location_on",
                        "link": admin_changelist("ezygrocery", "moholla"),
                    },
                    {
                        "title": _("দোকান সমূহ"),
                        "icon": "store",
                        "link": admin_changelist("ezygrocery", "shop"),
                    },
                ],
            },
            {
                "title": _("📦 পণ্য ব্যবস্থাপনা"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("🏪 দোকানে পণ্য যোগ"),
                        "icon": "add_shopping_cart",
                        "link": "/admin/ezygrocery/store-product-manager/",
                    },
                    {
                        "title": _("ক্যাটাগরি সমূহ"),
                        "icon": "category",
                        "link": admin_changelist("ezygrocery", "category"),
                    },
                    {
                        "title": _("মূল পণ্য সমূহ"),
                        "icon": "inventory_2",
                        "link": admin_changelist("ezygrocery", "masterproduct"),
                    },
                    {
                        "title": _("দোকানের পণ্য সমূহ"),
                        "icon": "storefront",
                        "link": admin_changelist("ezygrocery", "shopproduct"),
                    },
                    {
                        "title": _("পণ্য রিভিউ"),
                        "icon": "star_rate",
                        "link": admin_changelist("ezygrocery", "masterproductreview"),
                    },
                ],
            },
            {
                "title": _("🛒 অর্ডার ব্যবস্থাপনা"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("অর্ডার সমূহ"),
                        "icon": "receipt_long",
                        "link": admin_changelist("ezygrocery", "order"),
                    },
                    {
                        "title": _("অর্ডার আইটেম"),
                        "icon": "list_alt",
                        "link": admin_changelist("ezygrocery", "orderitem"),
                    },
                    {
                        "title": _("রিফান্ড রিকোয়েস্ট"),
                        "icon": "currency_exchange",
                        "link": admin_changelist("ezygrocery", "refundrequest"),
                    },
                    {
                        "title": _("কার্ট সমূহ"),
                        "icon": "shopping_cart",
                        "link": admin_changelist("ezygrocery", "cart"),
                    },
                    {
                        "title": _("কার্ট আইটেম"),
                        "icon": "shopping_basket",
                        "link": admin_changelist("ezygrocery", "cartitem"),
                    },
                ],
            },
            {
                "title": _("👥 গ্রাহক ও ব্যবহারকারী"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("ব্যবহারকারী"),
                        "icon": "people",
                        "link": lambda request: reverse_lazy("admin:ezygrocery_user_changelist"),
                    },
                    {
                        "title": _("গ্রুপ"),
                        "icon": "group",
                        "link": lambda request: reverse_lazy("admin:auth_group_changelist"),
                    },
                    {
                        "title": _("গ্রাহক প্রোফাইল"),
                        "icon": "person",
                        "link": admin_changelist("ezygrocery", "customer"),
                    },
                ],
            },
            {
                "title": _("🚴 ডেলিভারি ব্যবস্থাপনা"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("রাইডার সমূহ"),
                        "icon": "delivery_dining",
                        "link": admin_changelist("ezygrocery", "rider"),
                    },
                    {
                        "title": _("রাইডার আর্নিং"),
                        "icon": "payments",
                        "link": admin_changelist("ezygrocery", "riderearning"),
                    },
                    {
                        "title": _("ক্যাশ ডিপোজিট"),
                        "icon": "account_balance_wallet",
                        "link": admin_changelist("ezygrocery", "ridercashdeposit"),
                    },
                    {
                        "title": _("ডেলিভারি জোন"),
                        "icon": "map",
                        "link": admin_changelist("ezygrocery", "deliveryzone"),
                    },
                    {
                        "title": _("দূরত্ব স্ল্যাব"),
                        "icon": "straighten",
                        "link": admin_changelist("ezygrocery", "distanceslab"),
                    },
                    {
                        "title": _("সার্জ পলিসি"),
                        "icon": "trending_up",
                        "link": admin_changelist("ezygrocery", "surgepolicy"),
                    },
                ],
            },
            {
                "title": _("🎯 মার্কেটিং ও প্রমোশন"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("কুপন সমূহ"),
                        "icon": "local_offer",
                        "link": admin_changelist("ezygrocery", "coupon"),
                    },
                    {
                        "title": _("প্রমোশন সমূহ"),
                        "icon": "campaign",
                        "link": admin_changelist("ezygrocery", "promotion"),
                    },
                    {
                        "title": _("বিশেষ অফার"),
                        "icon": "star",
                        "link": admin_changelist("ezygrocery", "specialoffer"),
                    },
                    {
                        "title": _("হিরো স্লাইডার"),
                        "icon": "view_carousel",
                        "link": admin_changelist("ezygrocery", "heroslider"),
                    },
                ],
            },
            {
                "title": _("📝 কন্টেন্ট ও SEO"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("ব্লগ পোস্ট"),
                        "icon": "article",
                        "link": admin_changelist("ezygrocery", "blogpost"),
                    },
                    {
                        "title": _("FAQ সমূহ"),
                        "icon": "help_outline",
                        "link": admin_changelist("ezygrocery", "faq"),
                    },
                    {
                        "title": _("যোগাযোগ বার্তা"),
                        "icon": "contact_mail",
                        "link": admin_changelist("ezygrocery", "contactmessage"),
                    },
                    {
                        "title": _("সার্চ কোয়েরি"),
                        "icon": "search",
                        "link": admin_changelist("ezygrocery", "searchquery"),
                    },
                ],
            },
            {
                "title": _("📊 রিপোর্ট ও বিশ্লেষণ"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("দোকান বিক্রয় রিপোর্ট"),
                        "icon": "assessment",
                        "link": admin_changelist("ezygrocery", "shopsalesreport"),
                    },
                ],
            },
            {
                "title": _("⚙️ সেটিংস ও কনফিগারেশন"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": _("স্টোর সেটিংস"),
                        "icon": "settings",
                        "link": admin_changelist("ezygrocery", "storesettings"),
                    },
                    {
                        "title": _("সাইটম্যাপ কনফিগ"),
                        "icon": "public",
                        "link": admin_changelist("ezygrocery", "sitemapconfig"),
                    },
                ],
            },
        ],
    },
}

# Login/Logout URLs
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# ==================== REST FRAMEWORK ====================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'ezygrocery.api.pagination.StandardPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
    ],
    'EXCEPTION_HANDLER': 'ezygrocery.api.exceptions.custom_exception_handler',
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '2000/hour',
        'user': '5000/hour',
        'auth': '20/hour',
    },
}

from datetime import timedelta

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'EzyGrocery API',
    'DESCRIPTION': 'Multi-role shop API for customers, shop owners, riders, and admins.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
}

DEFAULT_CORS_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    'https://ezygrocery.com',
    'https://www.ezygrocery.com',
    'http://ezygrocery.com',
    'http://www.ezygrocery.com',
]
CORS_ALLOWED_ORIGINS = _env_list('CORS_ALLOWED_ORIGINS', DEFAULT_CORS_ORIGINS)
CORS_ALLOW_CREDENTIALS = True

if DEBUG:
    CORS_ALLOWED_ORIGIN_REGEXES = [
        r'^http://localhost:\d+$',
        r'^http://127\.0\.0\.1:\d+$',
    ]
else:
    CORS_ALLOWED_ORIGIN_REGEXES = []

DEFAULT_CSRF_TRUSTED_ORIGINS = [
    'https://ezygrocery.com',
    'https://www.ezygrocery.com',
    'https://api.ezygrocery.com',
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]
CSRF_TRUSTED_ORIGINS = _env_list('CSRF_TRUSTED_ORIGINS', DEFAULT_CSRF_TRUSTED_ORIGINS)
