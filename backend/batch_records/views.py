from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import MasterBatchRecord, MBRStep, BatchProductionRecord
from shared.models import ESignature
from .serializers import MasterBatchRecordSerializer, MBRStepSerializer, BatchProductionRecordSerializer
from accounts.permissions import MBRAuthorOrReadOnly, can_approve
from shared.workflow import transition
from shared.site_scoping import SiteScopedQuerysetMixin


class Locked(APIException):
    status_code = 409
    default_detail = 'This record is locked.'
    default_code = 'locked'


def template_review_blocker(mbr):
    """Why an MBR built from a docstudio template may not be approved yet, or None."""
    if not mbr.source_template or mbr.supersedes_id:
        return None  # not generated from a library template, or a revision of an already-approved MBR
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

    # ---- steps of a draft MBR / revision (approved and obsolete MBRs are locked) ----
    @staticmethod
    def _require_draft(mbr):
        if mbr.status != 'draft':
            raise Locked(f'This MBR is {mbr.status}; its steps are locked. Create a controlled revision to change them.')

    @staticmethod
    def _touch(mbr, user):
        """Record on the MBR itself (history + modified_by) that someone changed its steps."""
        mbr.modified_by = user
        mbr.save(update_fields=['modified_by', 'updated_at'])

    @staticmethod
    def _number_taken(mbr, number, exclude_pk=None):
        qs = mbr.steps.filter(step_number=number)
        return qs.exclude(pk=exclude_pk).exists() if exclude_pk else qs.exists()

    @action(detail=True, methods=['get', 'post'], url_path='steps')
    def steps(self, request, pk=None):
        mbr = self.get_object()
        if request.method == 'GET':
            return Response(MBRStepSerializer(mbr.steps.all(), many=True).data)
        self._require_draft(mbr)
        if not isinstance(request.data, dict):
            return Response({'error': 'Request body must be a JSON object.'}, status=400)
        data = dict(request.data)
        if data.get('step_number') in (None, ''):
            last = mbr.steps.order_by('-step_number').first()
            data['step_number'] = (last.step_number if last else 0) + 1
        ser = MBRStepSerializer(data=data)
        ser.is_valid(raise_exception=True)
        if self._number_taken(mbr, ser.validated_data['step_number']):
            return Response({'step_number': ['This MBR already has a step with that number.']}, status=400)
        with transaction.atomic():
            ser.save(mbr=mbr)
            self._touch(mbr, request.user)
        return Response(ser.data, status=201)

    @action(detail=True, methods=['get', 'put', 'patch', 'delete'], url_path=r'steps/(?P<step_id>[0-9]+)')
    def step_detail(self, request, pk=None, step_id=None):
        mbr = self.get_object()
        step = get_object_or_404(mbr.steps, pk=step_id)
        if request.method == 'GET':
            return Response(MBRStepSerializer(step).data)
        self._require_draft(mbr)
        if request.method == 'DELETE':
            # Allowed while the MBR is a draft; the deletion (who, when, what the step said) stays in history.
            with transaction.atomic():
                step.delete()
                self._touch(mbr, request.user)
            return Response(status=204)
        ser = MBRStepSerializer(step, data=request.data, partial=request.method == 'PATCH')
        ser.is_valid(raise_exception=True)
        number = ser.validated_data.get('step_number')
        if number is not None and self._number_taken(mbr, number, exclude_pk=step.pk):
            return Response({'step_number': ['This MBR already has a step with that number.']}, status=400)
        with transaction.atomic():
            ser.save()
            self._touch(mbr, request.user)
        return Response(ser.data)

    @staticmethod
    def _revision_blocker(mbr):
        """Why a revision cannot be approved yet (approvals #5: documented assessment + approved change control)."""
        if not mbr.supersedes_id:
            return None
        if not mbr.revision_reason.strip() or not mbr.impact_assessment.strip():
            return 'A revision needs a reason and a documented impact assessment before approval.'
        cc = mbr.change_control
        if cc is None:
            return 'A revision must reference a change control.'
        if cc.status not in ('IMPLEMENTATION', 'CLOSED'):
            return (f'Change control {cc.cc_id} is "{cc.status}". It must be approved (Implementation or Closed) '
                    'before this revision can be approved.')
        return None

    @action(detail=True, methods=['post'], url_path='revise')
    def revise(self, request, pk=None):
        """Create a controlled revision: a new draft copy of this approved MBR with a new version."""
        from quality.models import ChangeControl
        source = self.get_object()
        d = request.data if isinstance(request.data, dict) else {}
        if source.status != 'approved':
            return Response({'error': f'Only an approved MBR can be revised; this one is "{source.status}".'}, status=409)
        if source.revisions.filter(is_active=True, status='draft').exists():
            return Response({'error': 'A draft revision of this MBR already exists.'}, status=409)
        errors = {}
        new_version = d.get('new_version')
        if not isinstance(new_version, str) or not new_version.strip() or len(new_version) > 20:
            errors['new_version'] = 'Required: a version string of at most 20 characters.'
        elif new_version == source.version:
            errors['new_version'] = 'Must differ from the current version.'
        reason, assessment = d.get('revision_reason'), d.get('impact_assessment')
        if not isinstance(reason, str) or not reason.strip():
            errors['revision_reason'] = 'Required: why this MBR is being revised.'
        if not isinstance(assessment, str) or not assessment.strip():
            errors['impact_assessment'] = 'Required: the documented assessment of the change.'
        cc = None
        try:
            cc = ChangeControl.objects.filter(pk=d.get('change_control')).first()
        except (TypeError, ValueError):
            pass
        if cc is None:
            errors['change_control'] = 'Required: the id of an existing change control.'
        if errors:
            return Response(errors, status=400)
        if MasterBatchRecord.objects.filter(site=source.site, product=source.product, version=new_version).exists():
            return Response({'new_version': ['This version already exists for this product at this site.']}, status=400)

        try:
            with transaction.atomic():
                new = MasterBatchRecord.objects.create(
                    product=source.product, version=new_version, status='draft', site=source.site,
                    theoretical_yield=source.theoretical_yield, yield_formula=source.yield_formula,
                    description=source.description, source_template=source.source_template,
                    source_template_version=source.source_template_version, supersedes=source,
                    revision_reason=reason, impact_assessment=assessment, change_control=cc,
                    created_by=request.user, modified_by=request.user)
                for st in source.steps.all():
                    MBRStep.objects.create(
                        mbr=new, step_number=st.step_number, description=st.description, is_critical=st.is_critical,
                        esig_required=st.esig_required, expected_range=st.expected_range)
        except IntegrityError:
            return Response({'new_version': ['This version already exists for this product at this site.']}, status=400)
        return Response(MasterBatchRecordSerializer(new).data, status=201)

    @action(detail=True, methods=['get'], url_path='revisions')
    def revision_history(self, request, pk=None):
        """Every version of this MBR (oldest first) with its reason, change control and batch records."""
        mbr = self.get_object()
        root = mbr
        while root.supersedes_id:
            root = root.supersedes
        chain, queue = [], [root]
        while queue:
            node = queue.pop(0)
            chain.append(node)
            queue.extend(node.revisions.order_by('created_at'))
        out = []
        for v in chain:
            out.append({
                'id': str(v.pk), 'version': v.version, 'status': v.status, 'is_active': v.is_active,
                'supersedes': str(v.supersedes_id) if v.supersedes_id else None,
                'revision_reason': v.revision_reason, 'impact_assessment': v.impact_assessment,
                'change_control': v.change_control.cc_id if v.change_control_id else None,
                'created_at': v.created_at, 'created_by': v.created_by_id,
                'batch_records': [{'id': str(b.pk), 'batch_number': b.batch_number, 'status': b.status}
                                  for b in v.batch_records.filter(is_active=True).order_by('batch_number')],
            })
        return Response({'product': root.product, 'current_id': str(mbr.pk), 'versions': out})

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
        if action_name == 'approved':
            blocker = self._revision_blocker(mbr)
            if blocker:
                return Response({'error': blocker}, status=409)
        try:
            with transaction.atomic():
                transition(mbr, action_name, request.user, reason, esig_password)
                self._obsolete_replaced_version(mbr, request.user, action_name)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(MasterBatchRecordSerializer(mbr).data)

    @staticmethod
    def _obsolete_replaced_version(mbr, user, action_name):
        """Approving a revision obsoletes the version it replaces, in the same transaction and audited."""
        prev = mbr.supersedes
        if action_name != 'approved' or prev is None or prev.status != 'approved':
            return
        sig = ESignature.objects.filter(
            record_type='MasterBatchRecord', record_id=str(mbr.pk), action='approved').order_by('-signed_at').first()
        transition(prev, 'obsolete', user,
                   f'Superseded by approved version {mbr.version} (e-signature record {sig.pk if sig else "n/a"}).')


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
