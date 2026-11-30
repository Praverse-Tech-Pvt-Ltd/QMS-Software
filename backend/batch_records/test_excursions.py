from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from accounts.models import Site
from batch_records.models import BatchProductionRecord, BPRStep, Excursion, MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client
from quality.models import ChangeControl, Deviation
from shared.models import ESignature

User = get_user_model()
BPR = '/api/v1/batch-records/bpr/'
EXC = '/api/v1/batch-records/excursions/'


class ExcursionStageOneTests(TestCase):
    """Approvals #2, stage 1: record values, flag excursions, keep the original, hold critical steps."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        mk = lambda name, role: User.objects.create_user(username=name, password='Secret123!', role=role, site=self.site)  # noqa: E731
        self.op, self.op2 = mk('op', 'Production'), mk('op2', 'Production')
        self.qa, self.qa2, self.viewer = mk('qa', 'QA Manager'), mk('qa2', 'QA Head'), mk('view', 'Viewer')
        self.mbr = MasterBatchRecord.objects.create(product='Metformin', version='1', site=self.site, created_by=self.op)
        mkstep = lambda n, **kw: MBRStep.objects.create(mbr=self.mbr, step_number=n, description=f'Step {n}', **kw)  # noqa: E731
        self.crit = mkstep(1, is_critical=True, esig_required=True, expected_range='95-105', lower_limit='95', upper_limit='105')
        self.minor = mkstep(2, expected_range='8-12', lower_limit='8', upper_limit='12')
        self.text_only = mkstep(3, is_critical=True, esig_required=True, expected_range='as per specification')
        self.plain = mkstep(4)
        self.one_sided = mkstep(5, upper_limit='2.5')
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        self.bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.op, status='in_progress')

    def c(self, user=None):
        return jwt_client(user or self.op)

    def record(self, step, value, user=None, **extra):
        return self.c(user).patch(f'{BPR}{self.bpr.pk}/steps/{step.pk}/', dict({'actual_value': value, 'esig_password': 'Secret123!'}, **extra), format='json')

    def transition(self, action, user=None, **body):
        return self.c(user or self.qa).post(f'{BPR}{self.bpr.pk}/transition/', dict({'action': action}, **body), format='json')

    # --- recording and checking ---
    def test_in_range_value_recorded_with_server_stamped_user_and_time(self):
        r = self.record(self.crit, '100', completed_by=self.op2.pk, completed_at='2001-01-01T00:00:00Z')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.data['limit_check'], r.data['in_range'], r.data['excursion']), ('in_range', True, None))
        step = BPRStep.objects.get()
        self.assertEqual(step.completed_by, self.op)                       # client-supplied 'who' ignored
        self.assertGreater(step.completed_at.year, 2020)                   # ... and 'when'
        self.assertFalse(Excursion.objects.exists())

    def test_limits_are_inclusive(self):
        self.assertEqual(self.record(self.crit, '95').data['limit_check'], 'in_range')
        self.assertEqual(self.record(self.minor, '12').data['limit_check'], 'in_range')

    def test_one_sided_limit(self):
        self.assertEqual(self.record(self.one_sided, '-3').data['limit_check'], 'in_range')

    def test_step_without_numeric_limit_is_not_checked_never_reported_in_range(self):
        for step in (self.text_only, self.plain):
            r = self.record(step, 'anything at all')
            self.assertEqual((r.status_code, r.data['limit_check'], r.data['in_range']), (201, 'not_checked', None), step)
        self.assertFalse(Excursion.objects.exists())

    def test_non_numeric_value_on_a_limited_step_is_rejected(self):
        for bad in ('abc', '', '   ', 'NaN', 'Infinity', '1,5', 7, None):
            self.assertEqual(self.record(self.crit, bad).status_code, 400, repr(bad))
        self.assertFalse(BPRStep.objects.exists())

    def test_recorded_value_is_never_overwritten(self):
        self.record(self.minor, '10')
        r = self.record(self.minor, '11')
        self.assertEqual(r.status_code, 409)
        self.assertEqual(BPRStep.objects.get().actual_value, '10')

    def test_recording_only_while_in_progress_and_for_own_mbr_steps(self):
        for status in ('issued', 'completed', 'released'):
            BatchProductionRecord.objects.filter(pk=self.bpr.pk).update(status=status)
            self.assertEqual(self.record(self.minor, '10').status_code, 409, status)
        other = MasterBatchRecord.objects.create(product='Other', version='1', site=self.site, created_by=self.op)
        foreign = MBRStep.objects.create(mbr=other, step_number=1, description='x')
        BatchProductionRecord.objects.filter(pk=self.bpr.pk).update(status='in_progress')
        self.assertEqual(self.record(foreign, '1').status_code, 404)

    def test_viewer_cannot_record_and_other_site_cannot_see(self):
        self.assertEqual(self.record(self.minor, '10', user=self.viewer).status_code, 403)
        outsider = User.objects.create_user(
            username='out', password='Secret123!', role='Production', site=Site.objects.create(name='Pune', code='PUN'))
        self.assertEqual(self.record(self.minor, '10', user=outsider).status_code, 404)

    def test_steps_listing_shows_unrecorded_steps_as_unrecorded_not_zero(self):
        self.record(self.minor, '10')
        rows = {r['step_number']: r for r in self.c().get(f'{BPR}{self.bpr.pk}/steps/').data['steps']}
        self.assertTrue(rows[2]['recorded'])
        self.assertEqual(rows[2]['result']['actual_value'], '10')
        self.assertFalse(rows[1]['recorded'])
        self.assertIsNone(rows[1]['result'])

    # --- excursions ---
    def test_non_critical_excursion_is_flagged_but_does_not_hold(self):
        r = self.record(self.minor, '13.5')
        self.assertEqual((r.status_code, r.data['limit_check'], r.data['in_range']), (201, 'excursion', False))
        self.assertIsNotNone(r.data['excursion'])
        self.assertFalse(r.data['on_hold'])
        exc = Excursion.objects.get()
        self.assertEqual((exc.direction, exc.is_critical, exc.status, exc.site), ('above', False, 'open', self.site))
        self.assertEqual(self.record(self.plain, 'x').status_code, 201)              # processing continues
        self.assertEqual(self.transition('completed', self.op).status_code, 200)       # and the batch can complete

    def test_critical_excursion_retains_original_value_and_limits(self):
        r = self.record(self.crit, '90.50')
        self.assertEqual(r.status_code, 201, r.content)
        exc = Excursion.objects.get()
        self.assertEqual((exc.entered_value, exc.numeric_value, exc.direction), ('90.50', Decimal('90.5'), 'below'))
        self.assertEqual((exc.lower_limit, exc.upper_limit), (Decimal('95'), Decimal('105')))
        self.assertEqual((exc.recorded_by, exc.is_critical, exc.on_hold), (self.op, True, True))
        self.assertTrue(r.data['on_hold'])

    def test_limits_snapshot_survives_a_later_change_of_the_step(self):
        self.record(self.crit, '90')
        MBRStep.objects.filter(pk=self.crit.pk).update(lower_limit='80')   # even a (forbidden) change of the template
        self.assertEqual(Excursion.objects.get().lower_limit, Decimal('95'))

    def test_excursion_record_cannot_be_altered(self):
        self.record(self.crit, '90')
        exc = Excursion.objects.get()
        for field, value in (('entered_value', '99'), ('numeric_value', '99'), ('lower_limit', '1'), ('direction', 'above'),
                             ('is_critical', False), ('recorded_by', self.qa)):
            fresh = Excursion.objects.get(pk=exc.pk)
            setattr(fresh, field, value)
            with self.assertRaises(ValidationError, msg=field):
                fresh.save()

    def test_hold_blocks_further_steps_completion_and_release(self):
        self.record(self.crit, '90')
        blocked = self.record(self.minor, '10')
        self.assertEqual(blocked.status_code, 409)
        self.assertIn('on hold', blocked.data['error'])
        self.assertEqual(BPRStep.objects.count(), 1)
        for action in ('completed', 'released'):
            body = {'esig_password': 'Secret123!'} if action == 'released' else {}
            r = self.transition(action, **body)
            self.assertEqual(r.status_code, 409, (action, r.content))
        self.bpr.refresh_from_db()
        self.assertEqual(self.bpr.status, 'in_progress')
        self.assertTrue(self.c().get(f'{BPR}{self.bpr.pk}/steps/').data['on_hold'])

    def test_deviation_is_not_created_automatically_and_never_as_default_major(self):
        self.record(self.crit, '90')
        self.assertEqual(Deviation.objects.count(), 0)               # QA decides whether a deviation is needed (stage 2)
        step = BPRStep.objects.create(bpr=self.bpr, mbr_step=self.minor, completed_by=self.op, actual_value='99')
        self.assertIsNone(step.deviation_linked)
        self.assertEqual(Deviation.objects.count(), 0)

    # --- QA assessment clears the hold ---
    def test_assessment_requires_qa_not_the_recorder_rationale_and_signature(self):
        self.record(self.crit, '90')
        exc = Excursion.objects.get()
        url = f'{EXC}{exc.pk}/assess/'
        ok_body = {'rationale': 'Balance recalibrated; value re-verified; no product impact expected.', 'esig_password': 'Secret123!'}
        self.assertEqual(self.c(self.op2).post(url, ok_body, format='json').status_code, 403)      # not QA
        self.assertEqual(self.c(self.viewer).post(url, ok_body, format='json').status_code, 403)
        self.assertEqual(self.c(self.qa).post(url, dict(ok_body, rationale='  '), format='json').status_code, 400)
        self.assertEqual(self.c(self.qa).post(url, dict(ok_body, esig_password='wrong'), format='json').status_code, 400)
        self.assertEqual(self.c(self.qa).post(url, {'rationale': 'x'}, format='json').status_code, 400)  # no password
        exc.refresh_from_db()
        self.assertEqual((exc.status, ESignature.objects.filter(record_type='Excursion').count()), ('open', 0))
        self.assertTrue(exc.on_hold)

    def test_qa_who_recorded_the_value_cannot_assess_it(self):
        self.record(self.crit, '90', user=self.qa)
        exc = Excursion.objects.get()
        r = self.c(self.qa).post(f'{EXC}{exc.pk}/assess/', {'rationale': 'self', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 403)
        ok = {'rationale': 'ok', 'esig_password': 'Secret123!', 'deviation_required': False}
        self.assertEqual(self.c(self.qa2).post(f'{EXC}{exc.pk}/assess/', ok, format='json').status_code, 200)

    def test_assessment_clears_hold_signs_and_keeps_original_value(self):
        self.record(self.crit, '90')
        exc = Excursion.objects.get()
        body = {'rationale': 'Reviewed; within validated tolerance.', 'esig_password': 'Secret123!', 'deviation_required': False}
        r = self.c(self.qa).post(f'{EXC}{exc.pk}/assess/', body, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        exc.refresh_from_db()
        self.assertEqual((exc.status, exc.assessed_by, exc.entered_value), ('assessed', self.qa, '90'))
        self.assertIsNotNone(exc.assessed_at)
        sig = ESignature.objects.get(record_type='Excursion')
        self.assertEqual((sig.record_type, sig.record_id, sig.action, sig.user), ('Excursion', str(exc.pk), 'assessed', self.qa))
        self.assertFalse(exc.on_hold)
        self.assertEqual(self.record(self.minor, '10').status_code, 201)           # processing resumes
        self.assertEqual(self.transition('completed', self.op).status_code, 200)
        again = self.c(self.qa2).post(f'{EXC}{exc.pk}/assess/', dict(body, rationale='again'), format='json')
        self.assertEqual(again.status_code, 409)

    def test_excursions_are_listed_site_scoped_and_filterable(self):
        def rows(resp):
            return resp.data['results'] if isinstance(resp.data, dict) else resp.data

        self.record(self.crit, '90')
        listing = self.c(self.viewer).get(EXC)                                      # anyone signed in may read
        self.assertEqual(len(rows(listing)), 1)
        first = rows(listing)[0]
        self.assertEqual((first['entered_value'], first['step_number'], first['on_hold']), ('90', 1, True))
        self.assertEqual(len(rows(self.c().get(f'{EXC}?status=open'))), 1)
        self.assertEqual(len(rows(self.c().get(f'{EXC}?status=assessed'))), 0)
        outsider = User.objects.create_user(
            username='out', password='Secret123!', role='QA Head', site=Site.objects.create(name='Pune', code='PUN'))
        exc = Excursion.objects.get()
        self.assertEqual(self.c(outsider).get(f'{EXC}{exc.pk}/').status_code, 404)
        self.assertEqual(self.c(outsider).post(f'{EXC}{exc.pk}/assess/', {'rationale': 'x', 'esig_password': 'Secret123!'},
                                               format='json').status_code, 404)

    def test_excursion_history_records_the_user(self):
        self.record(self.crit, '90')
        exc = Excursion.objects.get()
        self.assertEqual(exc.history.first().history_user, self.op)
        self.assertEqual(BPRStep.objects.get().history.first().history_user, self.op)
        self.assertEqual(exc.created_by, self.op)


class NumericLimitsOnStepsTests(TestCase):
    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.op = User.objects.create_user(username='op', password='Secret123!', role='Production', site=self.site)
        self.mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.op)
        self.url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/steps/'

    def test_step_api_accepts_limits_and_rejects_inverted_ones(self):
        c = jwt_client(self.op)
        ok = c.post(self.url, {'description': 'Hardness', 'lower_limit': '8', 'upper_limit': '12.5'}, format='json')
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(ok.data['upper_limit'], '12.5000')
        bad = c.post(self.url, {'description': 'x', 'lower_limit': '9', 'upper_limit': '3'}, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(c.patch(f'{self.url}{ok.data["id"]}/', {'lower_limit': '20'}, format='json').status_code, 400)

    def test_revision_copies_limits(self):
        MBRStep.objects.create(mbr=self.mbr, step_number=1, description='H', lower_limit='8', upper_limit='12')
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        cc = ChangeControl.objects.create(title='t', description='d', justification='j', department='P', initiator=self.op)
        r = jwt_client(self.op).post(f'/api/v1/batch-records/mbr/{self.mbr.pk}/revise/', {
            'new_version': '2', 'revision_reason': 'r', 'impact_assessment': 'a', 'change_control': cc.pk}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        copied = MBRStep.objects.get(mbr_id=r.data['id'])
        self.assertEqual((copied.lower_limit, copied.upper_limit), (Decimal('8'), Decimal('12')))
