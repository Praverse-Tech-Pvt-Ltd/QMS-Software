from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from decimal import Decimal, InvalidOperation
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    MasterBatchRecord, MBRStep, BatchProductionRecord, BPRStep, Excursion, ExcursionRiskCriterion, StepCorrection,
    batch_hold, classify_correction, evaluate_limits,
)
from .serializers import (
    MasterBatchRecordSerializer, MBRStepSerializer, BatchProductionRecordSerializer, BPRStepSerializer,
    ExcursionSerializer, RiskCriterionSerializer, StepCorrectionSerializer,
)
from accounts.permissions import MBRAuthorOrReadOnly, RiskCriteriaManagerOrReadOnly, can_approve, can_make_effective
from shared.workflow import record_esignature, transition, verify_esignature
from shared.site_scoping import SiteScopedQuerysetMixin, require_site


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
            return f'Only draft MBRs can be removed; this one is "{obj.status}". It is part of the controlled record history.'
        if obj.batch_records.filter(is_active=True).exists():
            return 'This MBR has batch records and cannot be removed.'
        return None

    def get_queryset(self):
        qs = MasterBatchRecord.objects.filter(is_active=True)
        return self.scope_by_site(qs)

    def perform_create(self, serializer):
        # Golden rules 5 and 6: the server decides who and which site; the browser never does.
        user = self.request.user
        site = require_site(user)
        data = serializer.validated_data
        msg = {'version': ['An MBR with this product, version and variant already exists.']}
        if MasterBatchRecord.objects.filter(
                site=site, product=data['product'], version=data['version'], variant=data.get('variant', '')).exists():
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
        if source.status not in ('approved', 'effective'):
            return Response({'error': f'Only an approved or effective MBR can be revised; this one is "{source.status}".'}, status=409)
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
        if MasterBatchRecord.objects.filter(
                site=source.site, product=source.product, version=new_version, variant=source.variant).exists():
            return Response({'new_version': ['This version already exists for this product and variant at this site.']}, status=400)

        try:
            with transaction.atomic():
                new = MasterBatchRecord.objects.create(
                    product=source.product, version=new_version, variant=source.variant, status='draft', site=source.site,
                    theoretical_yield=source.theoretical_yield, yield_formula=source.yield_formula,
                    description=source.description, source_template=source.source_template,
                    source_template_version=source.source_template_version, supersedes=source,
                    revision_reason=reason, impact_assessment=assessment, change_control=cc,
                    created_by=request.user, modified_by=request.user)
                for st in source.steps.all():
                    MBRStep.objects.create(
                        mbr=new, step_number=st.step_number, description=st.description, is_critical=st.is_critical,
                        esig_required=st.esig_required, expected_range=st.expected_range,
                        lower_limit=st.lower_limit, upper_limit=st.upper_limit,
                        is_manufacturing_data=st.is_manufacturing_data)
        except IntegrityError:
            return Response({'new_version': ['This version already exists for this product and variant at this site.']}, status=400)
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
        if action_name == 'superseded':
            return Response({'error': 'An MBR is superseded automatically when a newer version becomes effective.'}, status=400)
        # Approvals #1: QA approves; the QA Head gives the final approval that makes it effective (both e-signed).
        # An author never approves or finalises their own version.
        if action_name == 'effective':
            if not can_make_effective(request.user):
                return Response({'error': 'Only the QA Head can give the final approval that makes an MBR effective.'}, status=403)
        elif not can_approve(request.user):
            return Response({'error': 'Only QA users can approve an MBR.'}, status=403)
        if action_name in ('approved', 'effective') and self._is_author(mbr, request.user):
            return Response({'error': 'You authored this MBR version, so you cannot approve it. '
                                      'A different QA user must approve.'}, status=403)
        if action_name in ('approved', 'effective'):
            # Approvals #3: a template that NexGen has not reviewed cannot be put into regulated use.
            blocker = self._template_blocker(mbr) or self._revision_blocker(mbr)
            if blocker:
                return Response({'error': blocker}, status=409)
        if action_name == 'effective' and mbr.status == 'approved':
            clash = self._effective_clash(mbr)
            if clash:
                return Response({'error': clash}, status=409)
        if action_name == 'effective' and mbr.status == 'approved':
            mbr.effective_at = timezone.now()
        try:
            with transaction.atomic():
                if action_name == 'effective' and mbr.status == 'approved':
                    # The replaced version goes first so there is never a moment with two effective versions.
                    self._supersede_previous(mbr, request.user)
                transition(mbr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(MasterBatchRecordSerializer(mbr).data)

    @staticmethod
    def _effective_clash(mbr):
        """Another effective version of the same product+variant at this site that this one does not replace."""
        others = MasterBatchRecord.objects.filter(
            site=mbr.site, product=mbr.product, variant=mbr.variant, status='effective', is_active=True).exclude(pk=mbr.pk)
        if mbr.supersedes_id:
            others = others.exclude(pk=mbr.supersedes_id)
        other = others.first()
        if other:
            return (f'Version {other.version} is already effective for this product and variant. Make this a revision of it '
                    '(POST .../revise/) so that it replaces that version in a controlled way.')
        return None

    @staticmethod
    def _supersede_previous(mbr, user):
        """When a revision becomes effective, the version it replaces becomes superseded (audited, same transaction)."""
        prev = mbr.supersedes
        if prev is not None and prev.status in ('approved', 'effective'):
            transition(prev, 'superseded', user,
                       f'Superseded by version {mbr.version} becoming effective (final approval recorded on that version).')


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
        site = require_site(user)
        mbr = serializer.validated_data['mbr']
        visible = self.scope_by_site(MasterBatchRecord.objects.filter(is_active=True, pk=mbr.pk))
        if not visible.exists():
            raise ValidationError({'mbr': ['Invalid MBR.']})  # same answer whether it exists at another site or not
        # Approvals #6: a new batch may only be started from the currently EFFECTIVE MBR. Draft, merely approved,
        # superseded and legacy-obsolete versions are blocked; batches already in progress are unaffected.
        if mbr.status != 'effective':
            raise ValidationError({'mbr': [f'Batch records can only be created from an effective MBR; this one is "{mbr.status}".']})
        serializer.save(created_by=user, modified_by=user, site=site)

    @staticmethod
    def _hold_message(bpr):
        held = list(batch_hold(bpr))
        if not held:
            return None
        steps = ', '.join(f'step {e.bpr_step.mbr_step.step_number}' for e in held)
        return (f'Batch {bpr.batch_number} is on hold: excursion(s) on critical {steps} await QA assessment. '
                'Further processing is blocked until QA has assessed them.')

    @staticmethod
    def _parse_value(text):
        try:
            value = Decimal(text.strip())
        except (InvalidOperation, AttributeError):
            return None
        return value if value.is_finite() else None

    @action(detail=True, methods=['get'], url_path='steps')
    def steps(self, request, pk=None):
        """Every step of the source MBR with what has been recorded against it (nothing is shown as 0 when unrecorded)."""
        bpr = self.get_object()
        recorded = {s.mbr_step_id: s for s in bpr.steps.all()}
        rows = []
        for ms in bpr.mbr.steps.all():
            rec = recorded.get(ms.pk)
            rows.append({
                'mbr_step': ms.pk, 'step_number': ms.step_number, 'description': ms.description,
                'is_critical': ms.is_critical, 'expected_range': ms.expected_range,
                'lower_limit': ms.lower_limit, 'upper_limit': ms.upper_limit,
                'recorded': rec is not None,
                'result': BPRStepSerializer(rec).data if rec else None,
            })
        return Response({'batch_number': bpr.batch_number, 'on_hold': bool(self._hold_message(bpr)), 'steps': rows})

    @action(detail=True, methods=['patch'], url_path=r'steps/(?P<mbr_step_id>[0-9]+)')
    def record_step(self, request, pk=None, mbr_step_id=None):
        """Record the actual value of one step. The server stamps who and when; the value is kept as entered."""
        bpr = self.get_object()
        mbr_step = get_object_or_404(bpr.mbr.steps, pk=mbr_step_id)
        if bpr.status != 'in_progress':
            return Response({'error': f'Values can only be recorded while the batch record is in progress; it is "{bpr.status}".'}, status=409)
        held = self._hold_message(bpr)
        if held:
            return Response({'error': held}, status=409)
        if bpr.steps.filter(mbr_step=mbr_step).exists():
            return Response({'error': 'This step already has a recorded value. A recorded value is never overwritten; '
                                      'changing it needs a documented correction.'}, status=409)
        value = request.data.get('actual_value') if isinstance(request.data, dict) else None
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            return Response({'actual_value': ['Required: the value as entered (text, at most 200 characters).']}, status=400)
        value = value.strip()

        low, high = mbr_step.lower_limit, mbr_step.upper_limit
        check, excursion_data, error = evaluate_limits(mbr_step, value)
        if error:
            return Response({'actual_value': [error]}, status=400)

        user = request.user
        # A step the template marks esig_required is e-signed by the person recording it (Part 11): the password
        # must be right BEFORE anything is saved, and a wrong or missing one records nothing.
        if mbr_step.esig_required:
            try:
                verify_esignature(user, request.data.get('esig_password') or '')
            except DjangoValidationError as e:
                return Response({'esig_password': e.messages}, status=400)
        now = timezone.now()
        with transaction.atomic():
            step = BPRStep.objects.create(bpr=bpr, mbr_step=mbr_step, completed_by=user, completed_at=now,
                                          actual_value=value, limit_check=check)
            if mbr_step.esig_required:
                sig = record_esignature(
                    user, 'BPRStep', step.pk, 'recorded',
                    meaning=f'I recorded the value "{value}" for step {mbr_step.step_number} of batch {bpr.batch_number}.',
                    manifest_extra=value)
                step.esignature = sig
                step.save(update_fields=['esignature'])      # through save(): recorded in history
            if excursion_data:
                Excursion.objects.create(
                    bpr=bpr, bpr_step=step, entered_value=value, lower_limit=low, upper_limit=high,
                    is_critical=mbr_step.is_critical, recorded_by=user, detected_at=now,
                    created_by=user, modified_by=user, site=bpr.site, **excursion_data)
        data = BPRStepSerializer(step).data
        data['on_hold'] = bool(self._hold_message(bpr))
        return Response(data, status=201)

    @action(detail=True, methods=['post'], url_path=r'steps/(?P<mbr_step_id>[0-9]+)/correct')
    def correct_step(self, request, pk=None, mbr_step_id=None):
        """
        Ask to change a recorded value. Needs a reason. A consequential correction (any actual manufacturing
        data, critical step, or a change of the limit result) waits for QA approval; a non-consequential one
        is applied now. Either way the original value stays and the before/after, time and user are kept.
        """
        bpr = self.get_object()
        step = get_object_or_404(bpr.steps.select_related('mbr_step'), mbr_step_id=mbr_step_id)
        if bpr.status not in ('in_progress', 'completed'):
            return Response({'error': f'Values can only be corrected while the batch record is in progress or completed; it is "{bpr.status}".'}, status=409)
        if step.corrections.filter(status='pending_qa').exists():
            return Response({'error': 'A correction of this step is already awaiting QA approval.'}, status=409)
        d = request.data if isinstance(request.data, dict) else {}
        new_value, reason = d.get('new_value'), d.get('reason')
        errors = {}
        if not isinstance(new_value, str) or not new_value.strip() or len(new_value.strip()) > 200:
            errors['new_value'] = 'Required: the corrected value (text, at most 200 characters).'
        if not isinstance(reason, str) or not reason.strip():
            errors['reason'] = 'Required: why the value is being corrected.'
        if errors:
            return Response(errors, status=400)
        new_value = new_value.strip()
        if new_value == step.actual_value:
            return Response({'new_value': ['This is already the recorded value.']}, status=400)
        new_check, _, error = evaluate_limits(step.mbr_step, new_value)
        if error:
            return Response({'new_value': [error]}, status=400)

        reasons = classify_correction(step, new_check)
        now = timezone.now()
        user = request.user
        with transaction.atomic():
            corr = StepCorrection.objects.create(
                bpr=bpr, bpr_step=step, status='pending_qa' if reasons else 'applied', previous_value=step.actual_value,
                new_value=new_value, reason=reason.strip(), consequential=bool(reasons), consequential_reasons=reasons,
                requested_by=user, requested_at=now, created_by=user, modified_by=user, site=bpr.site,
                **({} if reasons else {'decided_at': now, 'decision_note': 'Non-consequential correction: applied without QA approval.'}))
            if not reasons:
                corr.apply(user)
        return Response(StepCorrectionSerializer(corr).data, status=202 if reasons else 201)

    @action(detail=True, methods=['post'], url_path='transition')
    def do_transition(self, request, pk=None):
        bpr = self.get_object()
        action_name = request.data.get('action')
        reason = request.data.get('reason', '')
        esig_password = request.data.get('esig_password')
        if action_name == 'released' and not can_approve(request.user):
            return Response({'error': 'Only QA users can release a batch record.'}, status=403)
        # Approvals #2: an open excursion on a critical step holds the batch until QA has assessed it.
        if action_name in ('completed', 'released'):
            held = self._hold_message(bpr)
            if held:
                return Response({'error': held}, status=409)
            pending = bpr.corrections.filter(status='pending_qa').count()
            if pending:
                return Response({'error': f'{pending} correction(s) await QA approval; the recorded data is not final yet.'}, status=409)
        try:
            transition(bpr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(BatchProductionRecordSerializer(bpr).data)


class ExcursionViewSet(SiteScopedQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    """Excursions are created only by recording a value outside limits; QA assesses them here."""
    permission_classes = [IsAuthenticated]
    serializer_class = ExcursionSerializer

    def get_queryset(self):
        qs = Excursion.objects.filter(is_active=True).select_related('bpr', 'bpr_step__mbr_step').order_by('-detected_at')
        for param, field in (('bpr', 'bpr_id'), ('status', 'status')):
            if self.request.query_params.get(param):
                qs = qs.filter(**{field: self.request.query_params[param]})
        return self.scope_by_site(qs)

    @action(detail=True, methods=['post'], url_path='assess')
    def assess(self, request, pk=None):
        """
        QA assessment of an excursion, e-signed (approved decisions #2). Body:
          rationale, esig_password,
          deviation_required (true/false - QA decides, there is no default),
          severity (MINOR/MAJOR/CRITICAL, required when deviation_required, QA's own choice),
          criteria_answers: [{criterion, answer: yes|no|cannot_determine, note?}] - one per active risk criterion.
        Clears the hold. If a deviation is required a DRAFT Deviation is raised and linked.
        """
        exc = self.get_object()
        if not can_approve(request.user):
            return Response({'error': 'Only QA users can assess an excursion.'}, status=403)
        if exc.recorded_by_id == request.user.pk:
            return Response({'error': 'You recorded this value, so you cannot assess its excursion. Another QA user must.'}, status=403)
        if exc.status != 'open':
            return Response({'error': f'This excursion is already "{exc.status}".'}, status=409)
        d = request.data if isinstance(request.data, dict) else {}
        errors = {}
        rationale = d.get('rationale')
        if not isinstance(rationale, str) or not rationale.strip():
            errors['rationale'] = 'Required: the documented assessment of this excursion.'
        required = d.get('deviation_required')
        severity = d.get('severity', '')
        if not isinstance(required, bool):
            errors['deviation_required'] = 'Required: true or false. QA decides whether a formal deviation is needed.'
        elif required and severity not in ('MINOR', 'MAJOR', 'CRITICAL'):
            errors['severity'] = 'Required when a deviation is needed: MINOR, MAJOR or CRITICAL (chosen by QA, no default).'
        elif not required and severity not in ('', None):
            errors['severity'] = 'Severity applies only when a deviation is required.'
        snapshot, criteria_status, answer_errors = self._criteria_snapshot(exc, d.get('criteria_answers'))
        if answer_errors:
            errors['criteria_answers'] = answer_errors
        if errors:
            return Response(errors, status=400)

        exc.assessment_rationale = rationale.strip()
        exc.assessed_by = request.user
        exc.assessed_at = timezone.now()
        exc.deviation_required = required
        exc.severity = severity if required else ''
        exc.criteria_status = criteria_status
        exc.criteria_snapshot = snapshot
        try:
            with transaction.atomic():
                if required:
                    dev = self._raise_deviation(exc, request.user)
                    exc.deviation = dev
                    step = exc.bpr_step
                    step.deviation_linked = dev
                    step.save(update_fields=['deviation_linked'])      # through save(): recorded in history
                transition(exc, 'assessed', request.user, exc.assessment_rationale, d.get('esig_password'))
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(ExcursionSerializer(exc).data)

    @staticmethod
    def _criteria_snapshot(exc, answers):
        """Check QA answered every active criterion; return (snapshot, criteria_status, errors)."""
        active = list(ExcursionRiskCriterion.objects.filter(site=exc.site, is_active=True).order_by('order', 'created_at'))
        if not active:
            return [], 'none_configured', None
        if not isinstance(answers, list):
            return [], '', 'Required: an answer for each active risk criterion (list of {criterion, answer, note}).'
        by_id = {}
        for a in answers:
            if not isinstance(a, dict) or a.get('answer') not in ('yes', 'no', 'cannot_determine'):
                return [], '', 'Each answer must be yes, no or cannot_determine.'
            by_id[str(a.get('criterion'))] = a
        missing = [c.question[:40] for c in active if str(c.pk) not in by_id]
        unknown = set(by_id) - {str(c.pk) for c in active}
        if missing or unknown:
            return [], '', (f'Answer exactly the active criteria. Missing: {missing or "none"}; not active here: {sorted(unknown) or "none"}.')
        snap = [{'criterion': str(c.pk), 'question': c.question, 'answer': by_id[str(c.pk)]['answer'],
                 'note': str(by_id[str(c.pk)].get('note', ''))} for c in active]
        return snap, 'configured', None

    @staticmethod
    def _raise_deviation(exc, user):
        """A DRAFT deviation with QA's chosen severity (never a default). Needs the occurrence date the old code omitted."""
        from quality.models import Deviation
        step = exc.bpr_step.mbr_step
        return Deviation.objects.create(
            title=f'Excursion: batch {exc.bpr.batch_number}, step {step.step_number} - {step.description[:100]}',
            description=(f'Value "{exc.entered_value}" recorded on batch {exc.bpr.batch_number} step {step.step_number} '
                         f'({step.description}) is {exc.direction} the limit '
                         f'(lower {exc.lower_limit if exc.lower_limit is not None else "none"}, '
                         f'upper {exc.upper_limit if exc.upper_limit is not None else "none"}). '
                         f'QA assessment: {exc.assessment_rationale}'),
            risk_level=exc.severity,
            raised_by=user,
            department=user.department or 'Quality Assurance',
            occurrence_date=exc.detected_at.date(),
        )


class RiskCriterionViewSet(SoftDeleteMixin, SiteScopedQuerysetMixin, viewsets.ModelViewSet):
    """Excursion risk criteria: readable by anyone signed in, maintained by the QA Head (history keeps every change)."""
    permission_classes = [IsAuthenticated, RiskCriteriaManagerOrReadOnly]
    serializer_class = RiskCriterionSerializer

    def get_queryset(self):
        return self.scope_by_site(ExcursionRiskCriterion.objects.filter(is_active=True))

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(created_by=user, modified_by=user, site=require_site(user))

    def perform_update(self, serializer):
        serializer.save(modified_by=self.request.user)


class StepCorrectionViewSet(SiteScopedQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    """Corrections are created through /bpr/{id}/steps/{step}/correct/; QA decides consequential ones here."""
    permission_classes = [IsAuthenticated]
    serializer_class = StepCorrectionSerializer

    def get_queryset(self):
        qs = StepCorrection.objects.filter(is_active=True).select_related('bpr', 'bpr_step__mbr_step').order_by('-requested_at')
        for param, field in (('bpr', 'bpr_id'), ('status', 'status')):
            if self.request.query_params.get(param):
                qs = qs.filter(**{field: self.request.query_params[param]})
        return self.scope_by_site(qs)

    def _decide(self, request, new_status):
        corr = self.get_object()
        if not can_approve(request.user):
            return Response({'error': 'Only QA users can decide a correction.'}, status=403)
        if corr.requested_by_id == request.user.pk:
            return Response({'error': 'You requested this correction, so you cannot decide it. Another QA user must.'}, status=403)
        if corr.status != 'pending_qa':
            return Response({'error': f'This correction is already "{corr.status}".'}, status=409)
        d = request.data if isinstance(request.data, dict) else {}
        note = d.get('note', '')
        if new_status == 'rejected' and (not isinstance(note, str) or not note.strip()):
            return Response({'note': ['Required: why the correction is rejected.']}, status=400)
        corr.decided_by = request.user
        corr.decided_at = timezone.now()
        corr.decision_note = note.strip() if isinstance(note, str) else ''
        try:
            with transaction.atomic():
                transition(corr, new_status, request.user, corr.decision_note, d.get('esig_password'))
                if new_status == 'applied':
                    corr.apply(request.user)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(StepCorrectionSerializer(corr).data)

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        return self._decide(request, 'applied')

    @action(detail=True, methods=['post'], url_path='reject')
    def reject(self, request, pk=None):
        return self._decide(request, 'rejected')
