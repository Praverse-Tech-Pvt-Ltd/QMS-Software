from rest_framework import serializers

from .models import AiOutputRecord, AiReview


class AiOutputRecordSerializer(serializers.ModelSerializer):
    """Read-only view of an AI output record."""
    username = serializers.CharField(source='user.username', read_only=True)
    review_status = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = AiOutputRecord
        fields = [
            'id', 'user', 'username', 'site', 'feature', 'model',
            'prompt_version', 'input', 'sources', 'output', 'outcome',
            'review_status', 'review_count', 'created_at',
        ]
        read_only_fields = fields

    def _reviews(self, obj):
        # Uses prefetched reviews when the view provides them.
        return [r for r in obj.reviews.all() if r.is_active]

    def get_review_status(self, obj):
        """'pending' until a human has reviewed; then the latest decision."""
        reviews = self._reviews(obj)
        if not reviews:
            return 'pending'
        latest = max(reviews, key=lambda r: r.created_at)
        return latest.decision

    def get_review_count(self, obj):
        return len(self._reviews(obj))


class AiReviewSerializer(serializers.ModelSerializer):
    """Read-only view of a review. Reviewer is never taken from the client."""
    reviewer_username = serializers.CharField(
        source='reviewer.username', read_only=True)

    class Meta:
        model = AiReview
        fields = [
            'id', 'output_record', 'decision', 'final_text', 'diff',
            'reviewer', 'reviewer_username', 'site', 'created_at',
        ]
        read_only_fields = fields


class AiReviewCreateSerializer(serializers.Serializer):
    """Input for POST /outputs/{id}/review/. Nothing else is accepted."""
    decision = serializers.ChoiceField(choices=AiReview.DECISION_CHOICES)
    final_text = serializers.CharField(
        required=False, allow_blank=True, default='')
    esig_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['decision'] == AiReview.DECISION_EDIT \
                and not attrs['final_text'].strip():
            raise serializers.ValidationError(
                {'final_text': 'final_text is required for an edit.'})
        return attrs
