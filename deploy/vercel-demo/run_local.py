"""Serve the packaged review-deployment function locally (same code path as Vercel) on port 8000, for testing."""
import os
import sys
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('QMS_TMP', os.path.join(HERE, '.work', 'local-tmp'))
sys.path.insert(0, os.path.join(HERE, 'app', 'api'))
import index  # noqa: E402


class Threaded(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class Quiet(WSGIRequestHandler):
    def log_message(self, *a):
        pass


print('serving the packaged function on http://localhost:8000')
make_server('127.0.0.1', 8000, index.app, server_class=Threaded, handler_class=Quiet).serve_forever()
