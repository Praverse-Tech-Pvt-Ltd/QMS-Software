"""Settings for the Vercel review deployment. Imports the product settings and overrides only what must differ."""
import os

from config.settings import *  # noqa: F401,F403

TMP = os.environ.get('QMS_TMP', '/tmp')

DEBUG = False
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'review-deployment-only-' + 'x' * 40)
ALLOWED_HOSTS = ['*']
CSRF_TRUSTED_ORIGINS = ['https://*.vercel.app']
CORS_ALLOWED_ORIGIN_REGEXES = [r'^https://.*\.vercel\.app$']
CELERY_TASK_ALWAYS_EAGER = True          # no worker or broker on a serverless host
CELERY_TASK_EAGER_PROPAGATES = False
MEDIA_ROOT = os.path.join(TMP, 'media')  # bundled files are copied here at cold start (the function disk is read-only)
ROOT_URLCONF = 'demo_urls'               # product URLs plus the small compatibility endpoints below
LOGGING = {'version': 1, 'disable_existing_loggers': False,
           'handlers': {'console': {'class': 'logging.StreamHandler'}},
           'root': {'handlers': ['console'], 'level': 'WARNING'}}
