from django.db import IntegrityError, transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import MasterBatchRecord, BatchProductionRecord
from .serializers import MasterBatchRecordSerializer, BatchProductionRecordSerializer
from shared.workflow import transition
from shared.site_scoping import SiteScopedQuerysetMixin


class SoftDeleteMixin:
    """
    Golden rule 1: regulated records are never really deleted. DELETE soft-deletes (marks inactive)
    and is refused once the record has moved past its starting state, so a released or in-use record
    cannot silently disappear from the lists. Subclasses say why a record cannot be removed.
    """

    def delete_blocker(self, obj):
        """Return a reason string if obj must not be removed, else None."""
        return None

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        reason = self.delete_blocker(obj)
        if reason:
            return Response({'error': reason}, status=409)
        obj.soft_delete(request.user)
        return Response(status=204)


class MasterBatchRecordViewSet(SoftDeleteMixin, SiteScopedQuerysetMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = MasterBatchRecordSerializer

    def delete_blocker(self, obj):
        if obj.status != 'draft':
            return f'Only draft MBRs can be removed; this one is "{obj.status}". Use the transition to obsolete instead.'
        if obj.batch_records.filter(is_active=True).exists():
            return 'This MBR has batch records and cannot be removed.'
        return None

    def get_queryset(self):
        qs = MasterBatchRecord.objects.filter(is_active=True)
        return self.scope_by_site(qs)

    def perform_create(self, serializer):
        # Golden rules 5 and 6: the server decides who and which site; the browser never does.
        user = self.request.user
        site = getattr(user, 'site', None)
        data = serializer.validated_data
        msg = {'version': ['An MBR with this product and version already exists.']}
        if MasterBatchRecord.objects.filter(site=site, product=data['product'], version=data['version']).exists():
            raise ValidationError(msg)
        try:
            with transaction.atomic():
                serializer.save(created_by=user, modified_by=user, site=site)
        except IntegrityError:
            raise ValidationError(msg)  # lost a race with a concurrent create

    @action(detail=True, methods=['post'], url_path='transition')
    def do_transition(self, request, pk=None):
        mbr = self.get_object()
        action_name = request.data.get('action')
        reason = request.data.get('reason', '')
        esig_password = request.data.get('esig_password')
        try:
            transition(mbr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(MasterBatchRecordSerializer(mbr).data)


class BatchProductionRecordViewSet(SoftDeleteMixin, SiteScopedQuerysetMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = BatchProductionRecordSerializer

    def delete_blocker(self, obj):
        if obj.status != 'issued':
            return f'Only issued batch records (not yet started) can be removed; this one is "{obj.status}".'
        return None

    def get_queryset(self):
        qs = BatchProductionRecord.objects.filter(is_active=True)
        return self.scope_by_site(qs)

    def perform_create(self, serializer):
        # Golden rules 5 and 6: the server sets who and which site, and the MBR must be one this user may see.
        user = self.request.user
        mbr = serializer.validated_data['mbr']
        visible = self.scope_by_site(MasterBatchRecord.objects.filter(is_active=True, pk=mbr.pk))
        if not visible.exists():
            raise ValidationError({'mbr': ['Invalid MBR.']})  # same answer whether it exists at another site or not
        # Approvals #6: a new batch may only be started from an approved MBR (draft and obsolete are blocked).
        if mbr.status != 'approved':
            raise ValidationError({'mbr': [f'Batch records can only be created from an approved MBR; this one is "{mbr.status}".']})
        serializer.save(created_by=user, modified_by=user, site=getattr(user, 'site', None))

    @action(detail=True, methods=['post'], url_path='transition')
    def do_transition(self, request, pk=None):
        bpr = self.get_object()
        action_name = request.data.get('action')
        reason = request.data.get('reason', '')
        esig_password = request.data.get('esig_password')
        try:
            transition(bpr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(BatchProductionRecordSerializer(bpr).data)
