from django.db import IntegrityError, transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import MasterBatchRecord, BatchProductionRecord
from .serializers import MasterBatchRecordSerializer, BatchProductionRecordSerializer
from accounts.permissions import MBRAuthorOrReadOnly, can_approve
from shared.workflow import transition
from shared.site_scoping import SiteScopedQuerysetMixin


class Locked(APIException):
    status_code = 409
    default_detail = 'This record is locked.'
    default_code = 'locked'


def template_review_blocker(mbr):
    """Why an MBR built from a docstudio template may not be approved yet, or None."""
    if not mbr.source_template:
        return None  # not generated from a library template
    from docstudio.stage_library import LIBRARY_STATUS
    if mbr.source_template_version == LIBRARY_STATUS['version'] and LIBRARY_STATUS['expert_reviewed']:
        return None
    return (f'This MBR was generated from the "{mbr.source_template}" template (library version '
            f'{mbr.source_template_version}), which has not been reviewed and activated by the NexGen '
            f'pharmaceutical expert. It cannot be approved for regulated use yet.')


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
    permission_classes = [IsAuthenticated, MBRAuthorOrReadOnly]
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

    def perform_update(self, serializer):
        # Approvals #5: approved / obsolete MBRs are locked; Golden rule 5: server sets modified_by.
        status = serializer.instance.status
        if status != 'draft':
            raise Locked(f'This MBR is {status} and locked. Create a controlled revision to change it.')
        serializer.save(modified_by=self.request.user)

    @staticmethod
    def _is_author(mbr, user):
        """The creator, or anyone who changed this MBR (per its history), counts as its author."""
        return mbr.created_by_id == user.pk or mbr.history.filter(history_user=user).exists()

    @staticmethod
    def _template_blocker(mbr):
        return template_review_blocker(mbr)

    @action(detail=True, methods=['post'], url_path='transition')
    def do_transition(self, request, pk=None):
        mbr = self.get_object()
        action_name = request.data.get('action')
        reason = request.data.get('reason', '')
        esig_password = request.data.get('esig_password')
        # Approvals #1: QA alone approves (and obsoletes); an author never approves their own version.
        if not can_approve(request.user):
            return Response({'error': 'Only QA users can approve or obsolete an MBR.'}, status=403)
        if action_name == 'approved' and self._is_author(mbr, request.user):
            return Response({'error': 'You authored this MBR version, so you cannot approve it. '
                                      'A different QA user must approve.'}, status=403)
        # Approvals #3: a template that NexGen has not reviewed cannot be put into regulated use.
        if action_name == 'approved':
            blocker = self._template_blocker(mbr)
            if blocker:
                return Response({'error': blocker}, status=409)
        try:
            transition(mbr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(MasterBatchRecordSerializer(mbr).data)


class BatchProductionRecordViewSet(SoftDeleteMixin, SiteScopedQuerysetMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, MBRAuthorOrReadOnly]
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
        if action_name == 'released' and not can_approve(request.user):
            return Response({'error': 'Only QA users can release a batch record.'}, status=403)
        try:
            transition(bpr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(BatchProductionRecordSerializer(bpr).data)
