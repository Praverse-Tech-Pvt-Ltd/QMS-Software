"""
WP2 AI governance backbone: models only (no AI logic, prompts or model calls).

AiOutputRecord is a write-once evidence record of what an AI feature showed a
user. AiReview records the human decision on that output.
"""
import difflib

from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords

from shared.models import BaseModel


class ImmutableRecordError(Exception):
    """Raised on any attempt to change or remove an AiOutputRecord."""


class AppendOnlyQuerySet(models.QuerySet):
    """Blocks every bulk path that would change or remove rows."""

    def update(self, **kwargs):
        raise ImmutableRecordError('AI output records cannot be updated.')

    def bulk_update(self, objs, fields, batch_size=None):
        raise ImmutableRecordError('AI output records cannot be updated.')

    def delete(self):
        raise ImmutableRecordError('AI output records cannot be deleted.')

    def update_or_create(self, defaults=None, **kwargs):
        raise ImmutableRecordError('AI output records cannot be updated.')


class AiOutputRecord(BaseModel):
    """
    One AI answer shown to a user. Fully immutable once written.

    This deliberately overrides BaseModel's soft-delete and modified_by
    behaviour: is_active and modified_by stay as inert columns, and there is
    no HistoricalRecords because nothing can ever change.
    """
    OUTCOME_SHOWN = 'shown'
    OUTCOME_NO_SOURCE = 'no source found'
    OUTCOME_CHOICES = [
        (OUTCOME_SHOWN, 'Shown'),
        (OUTCOME_NO_SOURCE, 'No source found'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='ai_output_records',
    )
    feature = models.CharField(max_length=100)
    model = models.CharField(max_length=100)
    prompt_version = models.CharField(max_length=50)
    input = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    output = models.TextField(blank=True)
    outcome = models.CharField(max_length=20, choices=OUTCOME_CHOICES)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.feature} ({self.outcome}) {self.created_at:%Y-%m-%d %H:%M}'

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError(
                'AI output records are append-only and cannot be changed.')
        if self.site_id is None and getattr(self.user, 'site_id', None):
            self.site_id = self.user.site_id
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('AI output records cannot be deleted.')

    def soft_delete(self, user):
        raise ImmutableRecordError(
            'AI output records cannot be deactivated or deleted.')


def make_text_diff(original: str, final: str) -> str:
    """Unified text diff of the AI output against the reviewer's final text."""
    return ''.join(difflib.unified_diff(
        original.splitlines(keepends=True),
        final.splitlines(keepends=True),
        fromfile='ai_output',
        tofile='final_text',
    ))


class AiReview(BaseModel):
    """
    A reviewer's decision on one AiOutputRecord.

    `reviewer` must be set by server code from request.user, never from client
    input (PR 2 serializers must mark it read-only). `diff` is computed here,
    not accepted from callers.
    """
    DECISION_ACCEPT = 'accept'
    DECISION_EDIT = 'edit'
    DECISION_REJECT = 'reject'
    DECISION_CHOICES = [
        (DECISION_ACCEPT, 'Accept'),
        (DECISION_EDIT, 'Edit'),
        (DECISION_REJECT, 'Reject'),
    ]

    output_record = models.ForeignKey(
        AiOutputRecord,
        on_delete=models.PROTECT,
        related_name='reviews',
    )
    decision = models.CharField(max_length=10, choices=DECISION_CHOICES)
    final_text = models.TextField(blank=True)
    diff = models.TextField(blank=True, editable=False)
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='ai_reviews',
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.decision} on {self.output_record_id}'

    def save(self, *args, **kwargs):
        if self.decision == self.DECISION_ACCEPT and not self.final_text:
            self.final_text = self.output_record.output
        if self.decision == self.DECISION_EDIT and not self.final_text:
            raise ValueError('An edit review requires final_text.')
        if self.decision == self.DECISION_REJECT:
            self.final_text = ''
        self.diff = make_text_diff(
            self.output_record.output, self.final_text)
        if self.site_id is None:
            self.site_id = self.output_record.site_id
        # BaseModel.created_by mirrors the reviewer for new rows.
        if self._state.adding and not self.created_by_id:
            self.created_by_id = self.reviewer_id
        super().save(*args, **kwargs)
