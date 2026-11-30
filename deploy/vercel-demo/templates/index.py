"""Vercel entry point: the product's Django app, served as a WSGI function."""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, 'backend')
sys.path.insert(0, BACKEND)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# The function disk is read-only except the temp dir. Work on a private copy of the demo database and media.
# Changes made during a review live only as long as the instance does; the next cold start resets them.
TMP = os.environ.get('QMS_TMP', '/tmp')
os.makedirs(TMP, exist_ok=True)
DB = os.path.join(TMP, 'demo.sqlite3')
if not os.path.exists(DB):
    shutil.copyfile(os.path.join(BACKEND, 'demo_data', 'demo.sqlite3'), DB)
media_src = os.path.join(BACKEND, 'demo_data', 'media')
if os.path.isdir(media_src) and not os.path.exists(os.path.join(TMP, 'media')):
    shutil.copytree(media_src, os.path.join(TMP, 'media'))

os.environ['DATABASE_URL'] = 'sqlite:///' + DB
os.environ['DJANGO_SETTINGS_MODULE'] = 'demo_settings'

from django.core.wsgi import get_wsgi_application  # noqa: E402

_django = get_wsgi_application()

# The frontend calls these modules at /api/<module>/ while the backend serves them under /api/v1/<module>/.
# The review deployment bridges the two here, and adds the field names the screens read (see contract_adapter.py),
# so every screen loads. The product code is untouched.
import json  # noqa: E402

from contract_adapter import adapt  # noqa: E402

LEGACY = ('audits', 'complaints', 'nc', 'risks', 'suppliers', 'knowledge')
ADAPTED = ('audits', 'complaints', 'nc', 'risks', 'suppliers')


def app(environ, start_response):
    path = environ.get('PATH_INFO', '')
    for name in LEGACY:
        if path == f'/api/{name}' or path.startswith(f'/api/{name}/'):
            environ['PATH_INFO'] = path = '/api/v1/' + path[len('/api/'):]
            break
    wanted = environ.get('REQUEST_METHOD') == 'GET' and any(path.startswith(f'/api/v1/{n}/') for n in ADAPTED)
    if not wanted:
        return _django(environ, start_response)

    seen = {}

    def capture(status, headers, exc_info=None):
        seen['status'], seen['headers'] = status, headers
        return lambda data: None

    body = b''.join(_django(environ, capture))
    headers = seen['headers']
    if seen['status'].startswith('200') and any(k.lower() == 'content-type' and 'json' in v for k, v in headers):
        try:
            body = json.dumps(adapt(json.loads(body))).encode()
        except ValueError:
            pass
    headers = [(k, v) for k, v in headers if k.lower() != 'content-length'] + [('Content-Length', str(len(body)))]
    start_response(seen['status'], headers)
    return [body]
