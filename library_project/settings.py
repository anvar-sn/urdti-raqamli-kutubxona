import os
import tempfile
from pathlib import Path
import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


# Lightweight .env reader; real environment variables always take precedence.
def load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env(BASE_DIR / '.env')

IS_VERCEL = bool(os.getenv('VERCEL') or os.getenv('AWS_LAMBDA_FUNCTION_NAME'))
AUTO_BOOTSTRAP_DB = IS_VERCEL or os.getenv('AUTO_BOOTSTRAP_DB', '0') == '1'

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or os.getenv('SECRET_KEY') or 'urdti-library-prod-change-secret-key-2026'
DEBUG = os.getenv('DJANGO_DEBUG', '0' if IS_VERCEL else '1') == '1'

_raw_hosts = os.getenv('DJANGO_ALLOWED_HOSTS', '').strip()
if _raw_hosts:
    ALLOWED_HOSTS = [h.strip() for h in _raw_hosts.split(',') if h.strip()]
elif IS_VERCEL:
    ALLOWED_HOSTS = ['*']
else:
    ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver', '.vercel.app', '.onrender.com']

for _env_host in (
    os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip(),
    os.getenv('VERCEL_URL', '').strip(),
    os.getenv('VERCEL_PROJECT_PRODUCTION_URL', '').strip(),
):
    if _env_host and _env_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_env_host)

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        'CSRF_TRUSTED_ORIGINS',
        'https://*.vercel.app,https://*.onrender.com,http://localhost:8000,http://127.0.0.1:8000',
    ).split(',')
    if o.strip()
]
for _host in ALLOWED_HOSTS:
    if _host not in {'127.0.0.1', 'localhost', 'testserver', '*'} and not _host.startswith('.'):
        _origin = f'https://{_host}'
        if _origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(_origin)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'catalog',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'catalog.middleware.AutoBootstrapMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'library_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'catalog.context_processors.library_navigation',
            ]
        },
    }
]

WSGI_APPLICATION = 'library_project.wsgi.application'

# Neon / Vercel Postgres / Render Postgres / Local SQLite auto-detection
_DB_ENV_KEY = ''
DATABASE_URL = ''
_explicit_db_keys = (
    'DATABASE_URL',
    'POSTGRES_URL',
    'STORAGE_DATABASE_URL',
    'STORAGE_POSTGRES_URL',
    'STORAGE_URL',
    'POSTGRES_PRISMA_URL',
    'STORAGE_POSTGRES_PRISMA_URL',
    'POSTGRES_URL_NON_POOLING',
    'DATABASE_URL_UNPOOLED',
    'STORAGE_DATABASE_URL_UNPOOLED',
)
for _k in _explicit_db_keys:
    _v = os.getenv(_k, '').strip()
    if _v and _v.startswith(('postgres://', 'postgresql://')):
        DATABASE_URL = _v
        _DB_ENV_KEY = _k
        break

if not DATABASE_URL:
    for _k, _v in sorted(os.environ.items()):
        _sv = (_v or '').strip()
        if ('DATABASE_URL' in _k or 'POSTGRES_URL' in _k or _k.endswith('_URL')) and _sv.startswith(('postgres://', 'postgresql://')):
            DATABASE_URL = _sv
            _DB_ENV_KEY = _k
            break

DB_ENV_KEY_USED = _DB_ENV_KEY

if DATABASE_URL:
    _ssl_req = (
        'neon.tech' in DATABASE_URL
        or 'sslmode=require' in DATABASE_URL
        or 'pooler' in DATABASE_URL
        or 'supabase' in DATABASE_URL
        or (IS_VERCEL and 'localhost' not in DATABASE_URL and '127.0.0.1' not in DATABASE_URL)
    )
    DATABASES = {
        'default': dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=60 if IS_VERCEL else 600,
            conn_health_checks=True,
            ssl_require=_ssl_req,
        )
    }
elif os.getenv('DB_NAME'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DB_NAME'),
            'USER': os.getenv('DB_USER', 'library_user'),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', '127.0.0.1'),
            'PORT': os.getenv('DB_PORT', '5432'),
            'CONN_MAX_AGE': 60,
            'OPTIONS': {'connect_timeout': 5},
        }
    }
else:
    _sqlite_path = (Path(tempfile.gettempdir()) / 'urdti_db.sqlite3') if IS_VERCEL else (BASE_DIR / 'db.sqlite3')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': _sqlite_path,
            'OPTIONS': {'timeout': 20},
        }
    }

AUTH_USER_MODEL = 'catalog.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'uz-latn'
TIME_ZONE = 'Asia/Tashkent'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
WHITENOISE_USE_FINDERS = True

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if (DEBUG or IS_VERCEL)
            else 'whitenoise.storage.CompressedStaticFilesStorage'
        )
    },
}

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'home'

FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # 14 kun
SESSION_SAVE_EVERY_REQUEST = True
if IS_VERCEL:
    # Serverless konteynerlar almashganda ham foydalanuvchi sessiyasi uzilmasligi uchun
    SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
CSRF_COOKIE_HTTPONLY = False
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'same-origin'

if not DEBUG:
    SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', '0' if IS_VERCEL else '1') == '1'
    SECURE_REDIRECT_EXEMPT = [r'^healthz/$']
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

EMAIL_BACKEND = os.getenv('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.getenv('EMAIL_HOST', '')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', '1') == '1'
