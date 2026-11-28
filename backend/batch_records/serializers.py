from rest_framework import serializers
from .models import MasterBatchRecord, MBRStep, BatchProductionRecord, BPRStep, Excursion, ExcursionRiskCriterion, StepCorrection


class MBRStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = MBRStep
        fields = ['id', 'step_number', 'description', 'is_critical', 'esig_required', 'expected_range',
                  'lower_limit', 'upper_limit', 'is_manufacturing_data']

    def validate_step_number(self, value):
        if value < 1:
            raise serializers.ValidationError('Step numbers start at 1.')
        return value

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError('A step needs a description.')
        return value

    def validate(self, attrs):
        # Same rule the generator enforces: a critical step is e-signed.
        critical = attrs.get('is_critical', getattr(self.instance, 'is_critical', False))
        esig = attrs.get('esig_required', getattr(self.instance, 'esig_required', False))
        if critical and not esig:
            raise serializers.ValidationError({'esig_required': 'A critical step must require an e-signature.'})
        low = attrs.get('lower_limit', getattr(self.instance, 'lower_limit', None))
        high = attrs.get('upper_limit', getattr(self.instance, 'upper_limit', None))
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({'lower_limit': 'The lower limit cannot be above the upper limit.'})
        return attrs


class MasterBatchRecordSerializer(serializers.ModelSerializer):
    steps = MBRStepSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    change_control_ref = serializers.CharField(source='change_control.cc_id', read_only=True, default=None)

    REVISION_FIELDS = ('change_control', 'impact_assessment', 'revision_reason')

    def validate(self, attrs):
        # Revision details belong to a draft revision (created through /revise/), not to ordinary MBRs.
        given = [f for f in self.REVISION_FIELDS if f in attrs]
        if given and (self.instance is None or not self.instance.supersedes_id):
            raise serializers.ValidationError({f: 'Only a revision of an approved MBR has this field; use /revise/.' for f in given})
        return attrs

    class Meta:
        model = MasterBatchRecord
        fields = [
            'id', 'product', 'version', 'variant', 'status', 'status_display', 'effective_at',
            'theoretical_yield', 'yield_formula', 'description',
            'supersedes', 'revision_reason', 'impact_assessment', 'change_control', 'change_control_ref',
            'created_at', 'updated_at', 'steps',
        ]
        # Golden rule 3: status changes only through the /transition endpoint (which checks the move and the e-signature).
        read_only_fields = ['id', 'status', 'effective_at', 'supersedes', 'created_at', 'updated_at']


class BPRStepSerializer(serializers.ModelSerializer):
    in_range = serializers.SerializerMethodField()
    excursion = serializers.SerializerMethodField()
    corrected = serializers.SerializerMethodField()
    corrections = serializers.SerializerMethodField()

    class Meta:
        model = BPRStep
        fields = ['id', 'mbr_step', 'completed_by', 'completed_at', 'actual_value', 'original_value', 'corrected',
                  'corrections', 'limit_check', 'in_range', 'excursion', 'deviation_linked', 'esignature', 'signed']
        read_only_fields = fields

    signed = serializers.SerializerMethodField()

    def get_signed(self, obj):
        return obj.esignature_id is not None

    def get_corrected(self, obj):
        return bool(obj.original_value) and obj.actual_value != obj.original_value

    def get_corrections(self, obj):
        return [{'id': str(c.pk), 'status': c.status, 'previous_value': c.previous_value, 'new_value': c.new_value,
                 'consequential': c.consequential} for c in obj.corrections.order_by('requested_at')]

    def get_in_range(self, obj):
        """True / False, or None when the step had no numeric limit (never reported as 'in range' then)."""
        return {'in_range': True, 'excursion': False}.get(obj.limit_check)

    def get_excursion(self, obj):
        exc = obj.excursions.first()
        return str(exc.pk) if exc else None


class ExcursionSerializer(serializers.ModelSerializer):
    step_number = serializers.IntegerField(source='bpr_step.mbr_step.step_number', read_only=True)
    step_description = serializers.CharField(source='bpr_step.mbr_step.description', read_only=True)
    batch_number = serializers.CharField(source='bpr.batch_number', read_only=True)
    on_hold = serializers.BooleanField(read_only=True)

    class Meta:
        model = Excursion
        fields = ['id', 'bpr', 'batch_number', 'bpr_step', 'step_number', 'step_description', 'status', 'on_hold',
                  'is_critical', 'entered_value', 'numeric_value', 'lower_limit', 'upper_limit', 'direction',
                  'recorded_by', 'detected_at', 'assessment_rationale', 'assessed_by', 'assessed_at',
                  'deviation_required', 'severity', 'criteria_status', 'criteria_snapshot', 'deviation', 'deviation_ref']
        read_only_fields = fields

    deviation_ref = serializers.CharField(source='deviation.deviation_id', read_only=True, default=None)


class RiskCriterionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExcursionRiskCriterion
        fields = ['id', 'question', 'guidance', 'order', 'is_active', 'expert_reviewed', 'created_at', 'updated_at']
        read_only_fields = ['id', 'is_active', 'expert_reviewed', 'created_at', 'updated_at']

    def validate_question(self, value):
        if not value.strip():
            raise serializers.ValidationError('A criterion needs a question.')
        return value.strip()


class BatchProductionRecordSerializer(serializers.ModelSerializer):
    steps = BPRStepSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = BatchProductionRecord
        fields = [
            'id', 'mbr', 'batch_number', 'manufacture_date',
            'status', 'status_display', 'actual_yield',
            'created_at', 'updated_at', 'steps',
        ]
        # Golden rule 3: status changes only through the /transition endpoint (which checks the move and the e-signature).
        read_only_fields = ['id', 'status', 'created_at', 'updated_at']

    def validate(self, attrs):
        # Approvals #6: the exact MBR version a batch was started from is an immutable reference.
        if self.instance is not None and 'mbr' in attrs and attrs['mbr'] != self.instance.mbr:
            raise serializers.ValidationError({'mbr': 'The source MBR of a batch record cannot be changed.'})
        return attrs


class StepCorrectionSerializer(serializers.ModelSerializer):
    step_number = serializers.IntegerField(source='bpr_step.mbr_step.step_number', read_only=True)
    batch_number = serializers.CharField(source='bpr.batch_number', read_only=True)
    original_value = serializers.CharField(source='bpr_step.original_value', read_only=True)

    class Meta:
        model = StepCorrection
        fields = ['id', 'bpr', 'batch_number', 'bpr_step', 'step_number', 'status', 'original_value', 'previous_value',
                  'new_value', 'reason', 'consequential', 'consequential_reasons', 'requested_by', 'requested_at',
                  'decided_by', 'decided_at', 'decision_note']
        read_only_fields = fields
