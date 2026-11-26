from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import AuditLog
from shared.site_scoping import SiteScopedQuerysetMixin
from shared.views import QA_STAFF_ROLES
from shared.workflow import verify_esignature

from .models import AiOutputRecord, AiReview
from .serializers import (
    AiOutputRecordSerializer, AiReviewCreateSerializer, AiReviewSerializer,
)

AUDIT_ACTION_BY_DECISION = {
    AiReview.DECISION_ACCEPT: 'APPROVE',
    AiReview.DECISION_EDIT: 'UPDATE',
    AiReview.DECISION_REJECT: 'REJECT',
}


def _is_qa_staff(user):
    return getattr(user, 'role', '') in QA_STAFF_ROLES


class AiOutputRecordViewSet(SiteScopedQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    """
    AI output records are evidence: list and retrieve only. Create happens
    server-side when an AI endpoint is called; there is no update or delete.
    QA staff see their whole site; everyone else sees only their own outputs.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = AiOutputRecordSerializer

    def get_queryset(self):
        qs = (AiOutputRecord.objects.filter(is_active=True)
              .select_related('user')
              .prefetch_related('reviews'))
        params = self.request.query_params
        if params.get('feature'):
            qs = qs.filter(feature=params['feature'])
        if params.get('outcome'):
            qs = qs.filter(outcome=params['outcome'])
        qs = self.scope_by_site(qs)
        if not _is_qa_staff(self.request.user):
            qs = qs.filter(user=self.request.user)
        return qs

    @extend_schema(
        request=AiReviewCreateSerializer, responses={201: AiReviewSerializer})
    @action(detail=True, methods=['post'], url_path='review')
    def review(self, request, pk=None):
        """
        Record a human decision (accept / edit / reject) on an AI output.
        Requires QA staff and an e-signature password. The reviewer, site and
        diff are set by the server, never by the client.
        """
        if not _is_qa_staff(request.user):
            return Response(
                {'error': 'Only QA staff can review AI output.'},
                status=status.HTTP_403_FORBIDDEN)
        record = self.get_object()
        serializer = AiReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            verify_esignature(request.user, data['esig_password'])
        except DjangoValidationError as exc:
            return Response(
                {'error': ' '.join(exc.messages)},
                status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            review = AiReview.objects.create(
                output_record=record,
                decision=data['decision'],
                final_text=data['final_text'],
                reviewer=request.user,
                created_by=request.user,
            )
            AuditLog.objects.create(
                user=request.user,
                user_email=request.user.email,
                action=AUDIT_ACTION_BY_DECISION[review.decision],
                content_type=ContentType.objects.get_for_model(AiReview),
                object_id=str(review.pk),
                changes={
                    'output_record': str(record.pk),
                    'decision': review.decision,
                    'feature': record.feature,
                },
            )
        return Response(
            AiReviewSerializer(review).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses=AiReviewSerializer(many=True))
    @action(detail=True, methods=['get'], url_path='reviews')
    def reviews(self, request, pk=None):
        """All reviews recorded against this output."""
        record = self.get_object()
        qs = record.reviews.filter(is_active=True).select_related('reviewer')
        return Response(AiReviewSerializer(qs, many=True).data)


class AiReviewViewSet(SiteScopedQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    """Reviews are created only via /outputs/{id}/review/; read-only here."""
    permission_classes = [IsAuthenticated]
    serializer_class = AiReviewSerializer

    def get_queryset(self):
        qs = (AiReview.objects.filter(is_active=True)
              .select_related('reviewer', 'output_record'))
        qs = self.scope_by_site(qs)
        if not _is_qa_staff(self.request.user):
            qs = qs.filter(output_record__user=self.request.user)
        return qs
