"""Product URLs plus endpoints the current frontend calls that the backend does not serve yet.

These exist only in the review deployment. They are listed in docs so the real gaps can be closed in the product.
"""
from django.urls import path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.urls import urlpatterns as product_urls
from quality.models import OOSInvestigation


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def oos_stats(request):
    """Shape the OOS list page expects (OOSStats in frontend/src/services/oos.service.ts)."""
    qs = OOSInvestigation.objects.all()
    count = lambda **kw: qs.filter(**kw).count()  # noqa: E731
    return Response({
        'total': qs.count(),
        'open': qs.filter(phase__in=['phase1', 'phase2']).count(),
        'phase1_pending': count(phase='phase1'),
        'phase2_pending': count(phase='phase2'),
        'closed_lab_error': count(phase='invalidated'),
        'closed_confirmed_oos': count(phase='confirmed_oos'),
    })


urlpatterns = [path('api/v1/oos/stats/', oos_stats)] + list(product_urls)
