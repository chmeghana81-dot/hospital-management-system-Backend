from urllib.parse import urlparse, parse_qsl
from dotenv import load_dotenv
import os
from pathlib import Path
from datetime import timedelta
import sys
import environ

BASE_DIR = Path(__file__).resolve().parent.parent

# Domain apps live in backend/apps/ but are imported by their short names
# ('doctors', 'billing', ...), so that directory goes on the import path.
# Always refer to them by the short name -- importing the same app under two
# paths would register its models twice.
sys.path.insert(0, str(BASE_DIR / 'apps'))

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ['localhost', '127.0.0.1']),
)
environ.Env.read_env(BASE_DIR / '.env')

SECRET_KEY = env('SECRET_KEY')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env('ALLOWED_HOSTS')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'drf_spectacular',

    # Domain apps
    'authentication',
    'departments',
    'doctors',
    'patients',
    'appointments',
    'prescriptions',
    'billing',
    'intelligence',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # Serves the built frontend's hashed assets. Must sit directly after
    # SecurityMiddleware so static files skip the rest of the stack.
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'hospital_core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'hospital_core.wsgi.application'


# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.postgresql',
#         'NAME': env('DB_NAME'),
#         'USER': env('DB_USER'),
#         'PASSWORD': env('DB_PASSWORD'),
#         'HOST': env('DB_HOST', default='localhost'),
#         'PORT': env('DB_PORT', default='5432'),
#         'OPTIONS': {
#             "sslmode": env('DB_SSLMODE', default='disable'),
#         },
#     }
# }


# Add these at the top of your settings.

# Replace the DATABASES section of your settings.py with this
tmpPostgres = urlparse(env("DATABASE_URL"))

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': tmpPostgres.path.replace('/', ''),
        'USER': tmpPostgres.username,
        'PASSWORD': tmpPostgres.password,
        'HOST': tmpPostgres.hostname,
        'PORT': 5432,
        'OPTIONS': dict(parse_qsl(tmpPostgres.query)),
    }
}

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

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ---------------------------------------------------------------------------
# Built frontend
#
# `npm run build` writes here. WHITENOISE_ROOT publishes the directory at the
# URL root, so the /assets/... paths inside index.html resolve without the
# frontend needing to know it is being served by Django. Anything not found
# there falls through to the SPA fallback view in hospital_core.views.
# ---------------------------------------------------------------------------
FRONTEND_DIST = BASE_DIR / 'frontend' / 'dist'

WHITENOISE_ROOT = FRONTEND_DIST
WHITENOISE_INDEX_FILE = False  # "/" is handled by the SPA view, not WhiteNoise

# Compresses Django's own static files (admin, DRF, Swagger UI). Deliberately
# not the *Manifest* variant: that hard-fails on any file missing from the
# manifest, which turns a cosmetic problem into a 500.
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'authentication.User'

# Replaces ModelBackend rather than sitting alongside it: it subclasses
# ModelBackend and accepts the same `username=` keyword, so the admin and
# createsuperuser still work, and a login costs one password hash, not two.
AUTHENTICATION_BACKENDS = ['authentication.backends.IdentifierBackend']

TEST_RUNNER = 'hospital_core.test_runner.AppsDiscoverRunner'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_CLASSES': (
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
        'rest_framework.throttling.ScopedRateThrottle',
    ),
    'DEFAULT_THROTTLE_RATES': {
        'anon': '60/hour',
        'user': '1000/hour',
        # Credential endpoints are the ones worth guessing at, so they get
        # their own much tighter budget via ScopedRateThrottle.
        'login': '10/min',
        'register': '30/hour',
        'password_change': '5/hour',
        # Sending mail costs real money and a reset link is a live credential,
        # so the request endpoint gets the tightest budget of the lot.
        'password_reset': '5/hour',
    },
}

SIMPLE_JWT = {
    # Short-lived access tokens: there is no way to revoke one before it
    # expires, so the window matters. Clients refresh with the refresh token.
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': False,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'VERIFYING_KEY': None,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# "Remember me" left unticked: the refresh token is meant to die with the
# browser session, and the server stops honouring it soon after in case a copy
# outlives it. Applied in authentication.tokens and preserved across rotation.
SESSION_REFRESH_TOKEN_LIFETIME = timedelta(hours=12)

# ---------------------------------------------------------------------------
# Password reset
#
# The emailed link points at the SPA route that collects the new password, so
# the API needs to know where the frontend lives. The token itself is derived
# from the current password hash: using it, or changing the password any other
# way, invalidates it.
# ---------------------------------------------------------------------------
FRONTEND_URL = env('FRONTEND_URL', default='http://localhost:5173')
PASSWORD_RESET_TIMEOUT = env(
    'PASSWORD_RESET_TIMEOUT', cast=int, default=60 * 60)

# Console in development, so the reset flow is exercisable with no mail server
# at all -- the link is printed to the runserver output.
EMAIL_BACKEND = env('EMAIL_BACKEND', default=(
    'django.core.mail.backends.console.EmailBackend' if DEBUG
    else 'django.core.mail.backends.smtp.EmailBackend'))
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL',
                         default='no-reply@hospital.local')
EMAIL_HOST = env('EMAIL_HOST', default='')
EMAIL_PORT = env('EMAIL_PORT', cast=int, default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = env('EMAIL_USE_TLS', cast=bool, default=True)

# An explicit allowlist rather than CORS_ALLOW_ALL_ORIGINS, which combined with
# credentials lets any site on the internet make authenticated requests.
# Defaults cover the Vite and CRA dev servers.
CORS_ALLOWED_ORIGINS = env(
    'CORS_ALLOWED_ORIGINS',
    cast=list,
    default=['http://localhost:5173', 'http://127.0.0.1:5173',
             'http://localhost:3000', 'http://127.0.0.1:3000'],
)
CORS_ALLOW_CREDENTIALS = True

# ---------------------------------------------------------------------------
# Transport and cookie security
#
# Only enforced outside DEBUG so local http:// development keeps working.
# Verify with: python manage.py check --deploy
# ---------------------------------------------------------------------------
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = 31536000  # one year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    CSRF_TRUSTED_ORIGINS = env(
        'CSRF_TRUSTED_ORIGINS', cast=list, default=CORS_ALLOWED_ORIGINS)

# drf-spectacular settings
SPECTACULAR_SETTINGS = {
    'TITLE': 'Hospital Management System API',
    'DESCRIPTION': 'Complete REST API for Hospital Management System',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SWAGGER_UI_SETTINGS': {
        'persistAuthorization': True,
    },
    'COMPONENT_SPLIT_REQUEST': True,
}
