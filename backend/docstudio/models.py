from django.core.exceptions import ValidationError
from django.db import models
from simple_history.models import HistoricalRecords

from shared.models import BaseModel


class RegulatoryAssessment(BaseModel):
    """
    A retained record of one regulatory-trigger assessment and Regulatory Affairs' decision on it
    (approved decisions #13).

    The rules engine only identifies POTENTIAL impacts: what it said (facts, ruleset version, the triggers or
    "no rule matched" with its warning) is snapshotted when the assessment is created and never changes.
    Regulatory Affairs then confirms or overrides it with a reason and an e-signature; that decision is kept
    with who/when. 'No rule matched' never establishes that no filing is required.
    """
    STATUS = [
        ('pending_ra', 'Awaiting Regulatory Affairs'),
        ('confirmed', 'Confirmed by Regulatory Affairs'),
        ('overridden', 'Overridden by Regulatory Affairs'),
    ]
    TRANSITIONS = {'pending_ra': ['confirmed', 'overridden']}
    ESIG_REQUIRED_ACTIONS = ['confirmed', 'overridden']
    FIXED_FIELDS = ('title', 'description', 'change_control_id', 'facts', 'ruleset_version', 'ruleset_expert_reviewed',
                    'triggers', 'basis', 'no_rule_matched', 'engine_statement', 'created_by_id', 'site_id')
    DECISION_FIELDS = ('decision_reason', 'final_determination', 'decided_by_id', 'decided_at')

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    change_control = models.ForeignKey(
        'quality.ChangeControl', on_delete=models.PROTECT, null=True, blank=True, related_name='regulatory_assessments')
    status = models.CharField(max_length=12, choices=STATUS, default='pending_ra')

    # what the engine was given and what it said (snapshot)
    facts = models.JSONField()
    ruleset_version = models.CharField(max_length=30)
    ruleset_expert_reviewed = models.BooleanField()
    triggers = models.JSONField(default=list)
    basis = models.JSONField(default=dict)
    no_rule_matched = models.BooleanField()
    engine_statement = models.TextField(help_text='The wording shown with the result, including the no-rule-matched warning.')

    # Regulatory Affairs' decision
    decision_reason = models.TextField(blank=True)
    final_determination = models.TextField(blank=True)
    decided_by = models.ForeignKey('accounts.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    decided_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self._state.adding:
            old = RegulatoryAssessment.objects.filter(pk=self.pk).values('status', *self.FIXED_FIELDS, *self.DECISION_FIELDS).first()
            if old:
                changed = [f for f in self.FIXED_FIELDS if old[f] != getattr(self, f)]
                if changed:
                    raise ValidationError(f'What the engine said is retained as it was; cannot change {", ".join(changed)}.')
                if old['status'] != 'pending_ra':
                    changed = [f for f in self.DECISION_FIELDS if old[f] != getattr(self, f)]
                    if changed:
                        raise ValidationError(f'This assessment has been decided; cannot change {", ".join(changed)}.')
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.title} ({self.status})'
