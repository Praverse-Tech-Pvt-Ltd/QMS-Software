from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from accounts.models import Site
from batch_records.models import BatchProductionRecord, BPRStep, Excursion, ExcursionRiskCriterion, MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client
from quality.models import Deviation
from shared.models import ESignature

User = get_user_model()
BPR = '/api/v1/batch-records/bpr/'
EXC = '/api/v1/batch-records/excursions/'
CRIT = '/api/v1/batch-records/risk-criteria/'


class ExcursionAssessmentTests(TestCase):
    """Approvals #2, stage 2: QA decides deviation need and severity against configurable criteria."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        mk = lambda name, role: User.objects.create_user(  # noqa: E731
            username=name, password='Secret123!', role=role, site=self.site, department='Quality Assurance' if 'QA' in role else 'Production')
        self.op, self.qa, self.head, self.viewer = mk('op', 'Production'), mk('qa', 'QA Manager'), mk('head', 'QA Head'), mk('view', 'Viewer')
        self.mbr = MasterBatchRecord.objects.create(product='Metformin', version='1', site=self.site, created_by=self.op)
        self.step = MBRStep.objects.create(mbr=self.mbr, step_number=1, description='Compression force', is_critical=True,
                                           esig_required=True, lower_limit='95', upper_limit='105')
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        self.bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.op, status='in_progress')
        r = jwt_client(self.op).patch(f'{BPR}{self.bpr.pk}/steps/{self.step.pk}/', {'actual_value': '90', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.exc = Excursion.objects.get()
        self.url = f'{EXC}{self.exc.pk}/assess/'

    def c(self, user):
        return jwt_client(user)

    def criterion(self, question='Could a critical quality attribute be affected?', **kw):
        return ExcursionRiskCriterion.objects.create(question=question, site=self.site, created_by=self.head, **kw)

    def body(self, **over):
        return dict({'rationale': 'Assessed by QA.', 'esig_password': 'Secret123!', 'deviation_required': False}, **over)

    # --- the decision is QA's: no defaults ---
    def test_decision_is_required_and_there_is_no_default_severity(self):
        r = self.c(self.qa).post(self.url, {'rationale': 'x', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('deviation_required', r.data)
        for bad in ('yes', 1, None):
            self.assertEqual(self.c(self.qa).post(self.url, self.body(deviation_required=bad), format='json').status_code, 400, bad)
        self.assertEqual(Excursion.objects.get().status, 'open')

    def test_severity_required_when_deviation_needed_and_must_be_valid(self):
        for sev in (None, '', 'HIGH', 'major'):
            body = self.body(deviation_required=True)
            if sev is not None:
                body['severity'] = sev
            r = self.c(self.qa).post(self.url, body, format='json')
            self.assertEqual(r.status_code, 400, sev)
            self.assertIn('severity', r.data)
        self.assertEqual(Deviation.objects.count(), 0)
        self.assertEqual(self.c(self.qa).post(self.url, self.body(severity='MAJOR'), format='json').status_code, 400)  # no deviation => no severity

    # --- no criteria configured ---
    def test_without_configured_criteria_assessment_is_recorded_as_such(self):
        r = self.c(self.qa).post(self.url, self.body(), format='json')
        self.assertEqual(r.status_code, 200, r.content)
        exc = Excursion.objects.get()
        self.assertEqual((exc.criteria_status, exc.criteria_snapshot, exc.deviation_required, exc.severity), ('none_configured', [], False, ''))
        self.assertIsNone(exc.deviation)
        self.assertEqual(Deviation.objects.count(), 0)

    # --- configured criteria ---
    def test_every_active_criterion_must_be_answered(self):
        c1, c2 = self.criterion(order=1), self.criterion('Is product already distributed?', order=2)
        for answers in (None, [], [{'criterion': str(c1.pk), 'answer': 'no'}],
                        [{'criterion': str(c1.pk), 'answer': 'maybe'}, {'criterion': str(c2.pk), 'answer': 'no'}],
                        [{'criterion': str(c1.pk), 'answer': 'no'}, {'criterion': str(c2.pk), 'answer': 'no'}, {'criterion': '9999', 'answer': 'no'}]):
            r = self.c(self.qa).post(self.url, self.body(criteria_answers=answers), format='json')
            self.assertEqual(r.status_code, 400, answers)
            self.assertIn('criteria_answers', r.data)
        self.assertEqual(Excursion.objects.get().status, 'open')

    def test_answers_are_snapshotted_with_the_wording_they_were_given_against(self):
        c1 = self.criterion(order=1)
        c2 = self.criterion('Is product already distributed?', order=2)
        answers = [{'criterion': str(c1.pk), 'answer': 'yes', 'note': 'compression force drives hardness'},
                   {'criterion': str(c2.pk), 'answer': 'cannot_determine'}]
        r = self.c(self.qa).post(self.url, self.body(deviation_required=True, severity='CRITICAL', criteria_answers=answers), format='json')
        self.assertEqual(r.status_code, 200, r.content)
        exc = Excursion.objects.get()
        self.assertEqual(exc.criteria_status, 'configured')
        self.assertEqual([(a['question'], a['answer']) for a in exc.criteria_snapshot],
                         [('Could a critical quality attribute be affected?', 'yes'), ('Is product already distributed?', 'cannot_determine')])
        ExcursionRiskCriterion.objects.filter(pk=c1.pk).update(question='REWRITTEN LATER')
        self.assertEqual(Excursion.objects.get().criteria_snapshot[0]['question'], 'Could a critical quality attribute be affected?')

    def test_criteria_of_another_site_are_not_applied(self):
        other = Site.objects.create(name='Pune Plant', code='PUN')
        ExcursionRiskCriterion.objects.create(question='Other site only', site=other, created_by=self.head)
        self.assertEqual(self.c(self.qa).post(self.url, self.body(), format='json').status_code, 200)
        self.assertEqual(Excursion.objects.get().criteria_status, 'none_configured')

    def test_deactivated_criteria_are_not_required(self):
        c = self.criterion()
        c.soft_delete(self.head)
        self.assertEqual(self.c(self.qa).post(self.url, self.body(), format='json').status_code, 200)

    # --- deviation ---
    def test_deviation_required_raises_draft_deviation_with_qas_severity_and_links_it(self):
        r = self.c(self.qa).post(self.url, self.body(deviation_required=True, severity='MINOR'), format='json')
        self.assertEqual(r.status_code, 200, r.content)
        dev = Deviation.objects.get()
        self.assertEqual((dev.risk_level, dev.status, dev.raised_by, dev.department), ('MINOR', 'DRAFT', self.qa, 'Quality Assurance'))
        self.assertEqual(dev.occurrence_date, self.exc.detected_at.date())
        self.assertIn('B1', dev.title)
        self.assertIn('90', dev.description)
        exc = Excursion.objects.get()
        self.assertEqual((exc.deviation, exc.severity, exc.deviation_required, exc.status), (dev, 'MINOR', True, 'assessed'))
        self.assertEqual(r.data['deviation_ref'], dev.deviation_id)
        step = BPRStep.objects.get()
        self.assertEqual(step.deviation_linked, dev)
        self.assertEqual(step.history.order_by('history_id').last().deviation_linked_id, dev.pk)   # link recorded in history

    def test_failed_signature_creates_no_deviation_and_changes_nothing(self):
        r = self.c(self.qa).post(self.url, self.body(deviation_required=True, severity='MAJOR', esig_password='wrong'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual((Deviation.objects.count(), ESignature.objects.filter(record_type='Excursion').count()), (0, 0))
        exc = Excursion.objects.get()
        self.assertEqual((exc.status, exc.deviation_id, exc.deviation_required), ('open', None, None))
        self.assertIsNone(BPRStep.objects.get().deviation_linked)
        self.assertTrue(exc.on_hold)

    def test_not_required_decision_clears_hold_without_deviation(self):
        self.assertEqual(self.c(self.qa).post(self.url, self.body(rationale='Within validated tolerance, no impact.'), format='json').status_code, 200)
        self.assertEqual(Deviation.objects.count(), 0)
        self.assertFalse(Excursion.objects.get().on_hold)
        self.assertEqual(ESignature.objects.get(record_type='Excursion').action, 'assessed')

    def test_assessed_excursion_cannot_be_rewritten(self):
        self.c(self.qa).post(self.url, self.body(deviation_required=True, severity='MAJOR'), format='json')
        for field, value in (('severity', 'MINOR'), ('deviation_required', False), ('assessment_rationale', 'edited'),
                             ('criteria_status', 'configured'), ('criteria_snapshot', [{'x': 1}])):
            fresh = Excursion.objects.get()
            setattr(fresh, field, value)
            with self.assertRaises(ValidationError, msg=field):
                fresh.save()
        fresh = Excursion.objects.get()
        fresh.deviation = None
        with self.assertRaises(ValidationError):
            fresh.save()

    # --- criteria API ---
    def test_only_qa_head_maintains_criteria_everyone_reads(self):
        body = {'question': 'Is a critical quality attribute affected?', 'guidance': 'See specification', 'order': 1}
        for user in (self.op, self.qa, self.viewer):
            self.assertEqual(self.c(user).post(CRIT, body, format='json').status_code, 403, user.role)
        r = self.c(self.head).post(CRIT, body, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        crit = ExcursionRiskCriterion.objects.get()
        self.assertEqual((crit.site, crit.created_by, crit.expert_reviewed, crit.is_active), (self.site, self.head, False, True))
        listing = self.c(self.viewer).get(CRIT)
        rows = listing.data['results'] if isinstance(listing.data, dict) else listing.data
        self.assertEqual([x['question'] for x in rows], ['Is a critical quality attribute affected?'])

    def test_criteria_edits_and_deactivation_are_audited_and_QA_head_only(self):
        crit = self.criterion()
        url = f'{CRIT}{crit.pk}/'
        self.assertEqual(self.c(self.qa).patch(url, {'question': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.c(self.qa).delete(url).status_code, 403)
        self.assertEqual(self.c(self.head).patch(url, {'question': 'Reworded?', 'expert_reviewed': True, 'is_active': False}, format='json').status_code, 200)
        crit.refresh_from_db()
        self.assertEqual((crit.question, crit.expert_reviewed, crit.is_active, crit.modified_by), ('Reworded?', False, True, self.head))
        self.assertEqual(self.c(self.head).delete(url).status_code, 204)
        crit.refresh_from_db()
        self.assertFalse(crit.is_active)                       # soft delete: record still exists
        self.assertEqual(crit.history.first().history_user, self.head)
        self.assertEqual(self.c(self.head).get(url).status_code, 404)

    def test_blank_question_rejected_and_other_site_cannot_see_criteria(self):
        self.assertEqual(self.c(self.head).post(CRIT, {'question': '   '}, format='json').status_code, 400)
        crit = self.criterion()
        outsider = User.objects.create_user(username='o', password='Secret123!', role='QA Head', site=Site.objects.create(name='Pune', code='PUN'))
        self.assertEqual(self.c(outsider).get(f'{CRIT}{crit.pk}/').status_code, 404)
        self.assertEqual(self.c(outsider).patch(f'{CRIT}{crit.pk}/', {'question': 'hijack'}, format='json').status_code, 404)
