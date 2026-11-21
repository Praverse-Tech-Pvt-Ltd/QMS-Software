"""
Regulatory assessments: run the draft trigger rules, keep the result as a record, and let Regulatory Affairs
confirm or override it (approved decisions #13). The engine never decides a filing category.
"""
from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import MBR_AUTHOR_ROLES, REGULATORY_ROLES, is_regulatory, user_role
from shared.site_scoping import SiteScopedQuerysetMixin, require_site
from shared.workflow import transition

from . import regulatory_triggers
from .models import RegulatoryAssessment

REQUESTER_ROLES = MBR_AUTHOR_ROLES + REGULATORY_ROLES     # who may submit facts for assessment


class CanSubmitAssessment(BasePermission):
    """Anyone signed in may read; Production, QA and Regulatory Affairs users may submit; decisions are checked per action."""
    message = 'Only Production, QA and Regulatory Affairs users can submit a regulatory assessment.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS or getattr(view, 'action', None) in ('confirm', 'override'):
            return True
        return user_role(request.user) in REQUESTER_ROLES


class RegulatoryAssessmentSerializer(serializers.ModelSerializer):
    change_control_ref = serializers.CharField(source='change_control.cc_id', read_only=True, default=None)

    class Meta:
        model = RegulatoryAssessment
        fields = ['id', 'title', 'description', 'change_control', 'change_control_ref', 'status', 'facts',
                  'ruleset_version', 'ruleset_expert_reviewed', 'no_rule_matched', 'engine_statement', 'triggers',
                  'basis', 'decision_reason', 'final_determination', 'decided_by', 'decided_at', 'created_by',
                  'created_at']
        read_only_fields = fields


class AssessmentInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default='')
    change_control = serializers.IntegerField(required=False, allow_null=True, default=None)
    facts = serializers.DictField()

    def validate_change_control(self, value):
        if value is None:
            return None
        from quality.models import ChangeControl
        cc = ChangeControl.objects.filter(pk=value).first()
        if cc is None:
            raise serializers.ValidationError('No such change control.')
        return cc

    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError('A title is required.')
        return value.strip()

    def validate_facts(self, value):
        problems = regulatory_triggers.validate_facts(value)
        if problems:
            raise serializers.ValidationError(problems)
        if not any(value.get(k) is not None for k in regulatory_triggers.KNOWN_FACTS):
            raise serializers.ValidationError(
                'Supply at least one of the facts the rules look at; an assessment of nothing says nothing.')
        return value


class RegulatoryAssessmentViewSet(SiteScopedQuerysetMixin, mixins.CreateModelMixin, mixins.ListModelMixin,
                                  mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, CanSubmitAssessment]
    serializer_class = RegulatoryAssessmentSerializer

    def get_queryset(self):
        qs = RegulatoryAssessment.objects.filter(is_active=True).select_related('change_control')
        if self.request.query_params.get('status'):
            qs = qs.filter(status=self.request.query_params['status'])
        return self.scope_by_site(qs)

    def create(self, request, *args, **kwargs):
        data = AssessmentInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        result = regulatory_triggers.evaluate(v['facts'])
        status = result['status']
        note = result['basis']['note']
        statement = note or ('Rules identify potential impacts only. Regulatory Affairs must confirm or override '
                             'against current regional guidance.')
        user = request.user
        site = require_site(user)
        obj = RegulatoryAssessment.objects.create(
            title=v['title'], description=v['description'], change_control=v['change_control'], facts=v['facts'],
            ruleset_version=status['version'], ruleset_expert_reviewed=status['expert_reviewed'],
            triggers=result['triggers'], basis=result['basis'], no_rule_matched=not result['triggers'],
            engine_statement=statement, created_by=user, modified_by=user, site=site)
        return Response(RegulatoryAssessmentSerializer(obj).data, status=201)

    def _decide(self, request, new_status):
        obj = self.get_object()
        if not is_regulatory(request.user):
            return Response({'error': 'Only Regulatory Affairs can confirm or override a regulatory assessment.'}, status=403)
        if obj.status != 'pending_ra':
            return Response({'error': f'This assessment is already "{obj.status}".'}, status=409)
        d = request.data if isinstance(request.data, dict) else {}
        reason, final = d.get('reason'), d.get('final_determination', '')
        errors = {}
        if not isinstance(reason, str) or not reason.strip():
            errors['reason'] = 'Required: the reason for this decision.'
        if not isinstance(final, str):
            errors['final_determination'] = 'Must be text.'
        elif new_status == 'overridden' and not final.strip():
            errors['final_determination'] = 'Required when overriding: what Regulatory Affairs determines instead.'
        if errors:
            return Response(errors, status=400)
        obj.decision_reason = reason.strip()
        obj.final_determination = final.strip()
        obj.decided_by = request.user
        obj.decided_at = timezone.now()
        try:
            with transaction.atomic():
                transition(obj, new_status, request.user, obj.decision_reason, d.get('esig_password'))
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(RegulatoryAssessmentSerializer(obj).data)

    @action(detail=True, methods=['post'], url_path='confirm')
    def confirm(self, request, pk=None):
        return self._decide(request, 'confirmed')

    @action(detail=True, methods=['post'], url_path='override')
    def override(self, request, pk=None):
        return self._decide(request, 'overridden')
