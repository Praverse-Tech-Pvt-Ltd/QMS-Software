import threading
from types import SimpleNamespace

from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from simple_history.models import HistoricalRecords

# Thread-local storage to hold the current request
_thread_locals = threading.local()

_jwt = JWTAuthentication()


def get_current_user():
    return getattr(_thread_locals, 'user', None)


def _resolve_user(request):
    """
    The user making this request, or None.

    This API authenticates with JWT inside the DRF view, which runs AFTER middleware, so Django's
    request.user is anonymous for API calls. Resolve the bearer token here as well so audit logs and
    history records (21 CFR Part 11: who changed what) are attributed to the real user.
    Invalid/expired tokens are ignored here; DRF still rejects them with 401 in the view.
    """
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        return user
    try:
        result = _jwt.authenticate(request)
    except (AuthenticationFailed, TokenError):
        return None
    return result[0] if result else None


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = _resolve_user(request)
        # Store user in thread storage before view runs
        _thread_locals.user = user
        # simple_history reads the acting user from here for every HistoricalRecords model
        HistoricalRecords.context.request = SimpleNamespace(user=user) if user else None

        try:
            return self.get_response(request)
        finally:
            # Cleanup, even if the view raised, so a user never leaks into the next request on this thread
            if hasattr(_thread_locals, 'user'):
                del _thread_locals.user
            if hasattr(HistoricalRecords.context, 'request'):
                del HistoricalRecords.context.request
