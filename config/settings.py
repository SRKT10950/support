from pathlib import Path
from urllib.parse import urlparse, unquote, parse_qs
import os
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
def env(name, default=''):
    return os.environ.get(name, default)
def flag(name, default=False):
    return env(name, 'true' if default else 'false').lower() in ('1', 'true', 'yes')
def items(name, default=''):
    return [item.strip() for item in env(name, default).split(',') if item.strip()]

DEBUG = flag('DEBUG', True)
SECRET_KEY = env('SECRET_KEY', 'local-development-only-change-me' if DEBUG else '')
if not SECRET_KEY or (not DEBUG and (len(SECRET_KEY) < 32 or SECRET_KEY.startswith('replace-with-'))):
    raise ImproperlyConfigured('Production SECRET_KEY must have at least 32 characters.')
ALLOWED_HOSTS = items('ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver' if DEBUG else '')
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured('Set ALLOWED_HOSTS to your application domain and localhost.')
CSRF_TRUSTED_ORIGINS = items('CSRF_TRUSTED_ORIGINS')
INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'rest_framework', 'rest_framework.authtoken', 'tracker',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware', 'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware', 'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],
              'APP_DIRS':True,'OPTIONS':{'context_processors':[
                'django.template.context_processors.request','django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'config.wsgi.application'
database_url = env('DATABASE_URL')
if database_url:
    u = urlparse(database_url)
    if u.scheme not in ('postgres', 'postgresql') or not u.hostname or not u.path.strip('/'):
        raise ImproperlyConfigured('DATABASE_URL must be a PostgreSQL URL including database name.')
    q = parse_qs(u.query)
    opts = {key: q[key][0] for key in ('sslmode','sslrootcert','connect_timeout') if key in q}
    DATABASES = {'default':{'ENGINE':'django.db.backends.postgresql','NAME':unquote(u.path[1:]),
                'USER':unquote(u.username or ''),'PASSWORD':unquote(u.password or ''),
                'HOST':u.hostname,'PORT':u.port or 5432,'OPTIONS':opts,'CONN_MAX_AGE':60,
                'CONN_HEALTH_CHECKS':True}}
elif env('DB_HOST'):
    DATABASES = {'default':{'ENGINE':'django.db.backends.postgresql','NAME':env('DB_NAME','support_tracker'),
                'USER':env('DB_USER'),'PASSWORD':env('DB_PASSWORD'),'HOST':env('DB_HOST'),
                'PORT':env('DB_PORT','5432'),'OPTIONS':{'sslmode':env('DB_SSLMODE','prefer')},
                'CONN_MAX_AGE':60,'CONN_HEALTH_CHECKS':True}}
elif DEBUG:
    DATABASES = {'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'db.sqlite3'}}
else:
    raise ImproperlyConfigured('Configure DATABASE_URL or DB_HOST for PostgreSQL.')
AUTH_PASSWORD_VALIDATORS = [
    {'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator','OPTIONS':{'min_length':12}},
    {'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
LANGUAGE_CODE = 'en-us'
TIME_ZONE = env('TIME_ZONE','Asia/Kolkata')
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR/'staticfiles'
STATICFILES_DIRS = [BASE_DIR/'static']
STORAGES = {'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},
            'staticfiles':{'BACKEND':'whitenoise.storage.CompressedManifestStaticFilesStorage'}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'login'
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO','https')
SESSION_COOKIE_SECURE = flag('COOKIE_SECURE', not DEBUG)
CSRF_COOKIE_SECURE = flag('COOKIE_SECURE', not DEBUG)
SECURE_SSL_REDIRECT = flag('SSL_REDIRECT', False)
SECURE_REDIRECT_EXEMPT = [r'^health/$']
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
SECURE_HSTS_SECONDS = int(env('HSTS_SECONDS','0'))
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.TokenAuthentication','rest_framework.authentication.SessionAuthentication'],
    'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES':['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PAGINATION_CLASS':'tracker.pagination.RecentPagination',
    'PAGE_SIZE':100,
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
