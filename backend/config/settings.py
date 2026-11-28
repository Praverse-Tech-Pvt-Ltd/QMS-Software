"""
Django settings for config project.
"""

import os
from pathlib import Path
from datetime import timedelta
import dj_database_url
from dotenv import load_dotenv

load_dotenv()


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-d()gmde+uc^1fm)mxi0jb$-#9ptbutz8es#k!h8sj+jnuxq(pk'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = []

# Application definition

INSTALLED_APPS = [
    # Django Defaults
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-Party Apps
    'rest_framework',
    'rest_framework_simplejwt', # Explicitly adding this is good practice
    'drf_spectacular',
    'corsheaders', 

    # Third-party apps
    'simple_history',

    # Local Apps (Your Modules)
    'core',              # Shared logic & Audit Logs
    'accounts',          # Users & Roles
    'shared',            # BaseModel, ESignature, AI algorithms
    'dms',               # Document Management
    'quality',           # QMS Workflows (Deviation, CAPA, CC, OOS)
    'training',          # LMS
    # Phase 1 modules
    'audits',
    'complaints',
    'risk',
    'suppliers',
    'nonconformance',
    'knowledge',
    # Phase 2 modules
    'laboratory',
    'batch_records',
    'reports',
    # Phase 6 modules
    'logbooks',
    'stability',
    'environmental',
    'recall',
    # Phase 7 modules
    'docstudio',
    # Phase 8 / WP2
    'aigov',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware', # ✅ CORS must be first
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware', # ✅ Required for User
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    
    # ✅ Custom QMS Middleware
    'core.middleware.AuditMiddleware', # Captures user for Audit Logs
]

CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
]
# Frontend axios uses withCredentials (HttpOnly refresh-token cookie), so the
# browser rejects every API call unless this header is sent.
CORS_ALLOW_CREDENTIALS = True
# Lets the browser frontend read the AI output id header (WP2).
CORS_EXPOSE_HEADERS = ['X-AI-Output-Id']

AUTH_USER_MODEL = 'accounts.User'

ROOT_URLCONF = 'config.urls'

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
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
DATABASES = {
    'default': dj_database_url.config(default=os.environ.get('DATABASE_URL'))
}

# Redis & Celery
REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', REDIS_URL)
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Asia/Kolkata'
# Run tasks synchronously in dev so no worker is needed
if DEBUG:
    CELERY_TASK_ALWAYS_EAGER = True

# AI API keys (loaded from .env)
ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', '')
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')

# WP2 AI governance: model names recorded in AiOutputRecord / returned by seams.
AI_ANTHROPIC_MODEL = os.environ.get('AI_ANTHROPIC_MODEL', 'claude-sonnet-4-6')
AI_LOCAL_LLM_MODEL = os.environ.get('LOCAL_LLM_MODEL', 'local-model')
AI_STUB_MODEL = os.environ.get('AI_STUB_MODEL', 'template-stub')
AI_RULE_BASED_MODEL = 'rule-based'

# django-simple-history
SIMPLE_HISTORY_REVERT_DISABLED = True


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    { 'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator' },
    { 'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator' },
    { 'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator' },
    { 'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator' },
]


# REST Framework & JWT Configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'NexGen QMS API',
    'DESCRIPTION': 'REST API for the NexGen QMS platform.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
}


# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True


# Static & Media Files
STATIC_URL = 'static/'

# Where uploaded files (PDFs/Docs) will go
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'