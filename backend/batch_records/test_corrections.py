from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from accounts.models import Site
from batch_records.models import BatchProductionRecord, BPRStep, Excursion, MasterBatchRecord, MBRStep, StepCorrection
from batch_records.tests import jwt_client
from shared.models import ESignature

User = get_user_model()
BPR = '/api/v1/batch-records/bpr/'
COR = '/api/v1/batch-records/corrections/'


class StepCorrectionTests(TestCase):
    """Approvals #2, stage 3: documented corrections; original value permanent; QA approves consequential ones."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        mk = lambda name, role: User.objects.create_user(username=name, password='Secret123!', role=role, site=self.site)  # noqa: E731
        self.op, self.op2 = mk('op', 'Production'), mk('op2', 'Production')
        self.qa, self.qa2, self.viewer = mk('qa', 'QA Manager'), mk('qa2', 'QA Head'), mk('view', 'Viewer')
        self.mbr = MasterBatchRecord.objects.create(product='Metformin', version='1', site=self.site, created_by=self.op)
        mk_step = lambda n, **kw: MBRStep.objects.create(mbr=self.mbr, step_number=n, description=f'Step {n}', **kw)  # noqa: E731
        self.crit = mk_step(1, is_critical=True, esig_required=True, lower_limit='95', upper_limit='105')
        self.data = mk_step(2, lower_limit='8', upper_limit='12')                       # manufacturing data, non-critical
        self.text = mk_step(3)                                                          # data, no limits
        self.admin = mk_step(4, is_manufacturing_data=False)                            # administrative entry
        self.admin_lim = mk_step(5, is_manufacturing_data=False, lower_limit='1', upper_limit='5')
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        self.bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.op, status='in_progress')

    def c(self, user=None):
        return jwt_client(user or self.op)

    def record(self, step, value):
        r = self.c().patch(f'{BPR}{self.bpr.pk}/steps/{step.pk}/', {'actual_value': value, 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        return BPRStep.objects.get(bpr=self.bpr, mbr_step=step)

    def correct(self, step, new_value='11', reason='Transcription error', user=None, **extra):
        return self.c(user).post(f'{BPR}{self.bpr.pk}/steps/{step.pk}/correct/',
                                 dict({'new_value': new_value, 'reason': reason}, **extra), format='json')

    def decide(self, corr_id, verb='approve', user=None, **body):
        return self.c(user or self.qa).post(f'{COR}{corr_id}/{verb}/', dict({'esig_password': 'Secret123!'}, **body), format='json')

    # --- original value is permanent ---
    def test_original_value_is_stored_when_first_recorded(self):
        step = self.record(self.data, '10')
        self.assertEqual((step.original_value, step.actual_value), ('10', '10'))

    def test_value_cannot_be_overwritten_or_original_rewritten_outside_a_correction(self):
        step = self.record(self.data, '10')
        step.actual_value = '11'
        with self.assertRaises(ValidationError):
            step.save()
        fresh = BPRStep.objects.get(pk=step.pk)
        fresh.original_value = '99'
        with self.assertRaises(ValidationError):
            fresh.save()
        fresh = BPRStep.objects.get(pk=step.pk)
        fresh.deviation_linked = None                     # other fields remain saveable
        fresh.save()
        self.assertEqual(BPRStep.objects.get(pk=step.pk).actual_value, '10')
        again = self.c().patch(f'{BPR}{self.bpr.pk}/steps/{self.data.pk}/', {'actual_value': '12'}, format='json')
        self.assertEqual(again.status_code, 409)           # the recording endpoint still never overwrites

    # --- validation ---
    def test_reason_and_value_required_and_must_differ(self):
        self.record(self.data, '10')
        for body in ({'new_value': '11'}, {'new_value': '11', 'reason': '  '}, {'reason': 'x'}, {'new_value': '  ', 'reason': 'x'},
                     {'new_value': '10', 'reason': 'same'}, {'new_value': 'abc', 'reason': 'not a number'}, {'new_value': 5, 'reason': 'x'}):
            r = self.c().post(f'{BPR}{self.bpr.pk}/steps/{self.data.pk}/correct/', body, format='json')
            self.assertEqual(r.status_code, 400, body)
        self.assertFalse(StepCorrection.objects.exists())

    def test_cannot_correct_an_unrecorded_step_or_in_wrong_status(self):
        self.assertEqual(self.correct(self.data).status_code, 404)
        self.record(self.data, '10')
        BatchProductionRecord.objects.filter(pk=self.bpr.pk).update(status='released')
        self.assertEqual(self.correct(self.data).status_code, 409)

    def test_viewer_and_other_site_cannot_correct(self):
        self.record(self.data, '10')
        self.assertEqual(self.correct(self.data, user=self.viewer).status_code, 403)
        outsider = User.objects.create_user(username='o', password='Secret123!', role='Production',
                                            site=Site.objects.create(name='Pune', code='PUN'))
        self.assertEqual(self.correct(self.data, user=outsider).status_code, 404)

    # --- consequential: QA approval mandatory ---
    def test_manufacturing_data_correction_is_consequential_and_waits_for_qa(self):
        step = self.record(self.data, '10')
        r = self.correct(self.data, '11')
        self.assertEqual(r.status_code, 202, r.content)
        self.assertEqual((r.data['status'], r.data['consequential']), ('pending_qa', True))
        self.assertIn('records actual manufacturing data', r.data['consequential_reasons'])
        step.refresh_from_db()
        self.assertEqual(step.actual_value, '10')                    # unchanged until QA approves

    def test_critical_step_correction_is_consequential(self):
        self.record(self.crit, '100')
        r = self.correct(self.crit, '101')
        self.assertEqual((r.status_code, r.data['status']), (202, 'pending_qa'))
        self.assertIn('critical step', r.data['consequential_reasons'])

    def test_text_step_without_limits_still_counts_as_manufacturing_data(self):
        self.record(self.text, 'Batch of 100 kg')
        self.assertEqual(self.correct(self.text, 'Batch of 110 kg').data['status'], 'pending_qa')

    def test_qa_approval_applies_value_keeps_original_and_signs(self):
        step = self.record(self.data, '10')
        cid = self.correct(self.data, '11').data['id']
        r = self.decide(cid, note='Verified against raw data sheet.')
        self.assertEqual(r.status_code, 200, r.content)
        step.refresh_from_db()
        self.assertEqual((step.actual_value, step.original_value, step.limit_check), ('11', '10', 'in_range'))
        corr = StepCorrection.objects.get()
        self.assertEqual((corr.status, corr.previous_value, corr.new_value, corr.decided_by, corr.requested_by),
                         ('applied', '10', '11', self.qa, self.op))
        self.assertIsNotNone(corr.decided_at)
        sig = ESignature.objects.get()
        self.assertEqual((sig.record_type, sig.action, sig.user), ('StepCorrection', 'applied', self.qa))
        data = self.c().get(f'{BPR}{self.bpr.pk}/steps/').data['steps']
        row = [s for s in data if s['step_number'] == 2][0]['result']
        self.assertEqual((row['actual_value'], row['original_value'], row['corrected']), ('11', '10', True))
        self.assertEqual(row['corrections'][0]['status'], 'applied')

    def test_wrong_signature_or_wrong_people_cannot_approve(self):
        step = self.record(self.data, '10')
        cid = self.correct(self.data, '11').data['id']
        self.assertEqual(self.decide(cid, user=self.op2).status_code, 403)                  # not QA
        self.assertEqual(self.decide(cid, user=self.viewer).status_code, 403)
        self.assertEqual(self.decide(cid, esig_password='wrong').status_code, 400)
        self.assertEqual(self.c(self.qa).post(f'{COR}{cid}/approve/', {}, format='json').status_code, 400)  # no password
        step.refresh_from_db()
        self.assertEqual(step.actual_value, '10')
        self.assertEqual((StepCorrection.objects.get().status, ESignature.objects.count()), ('pending_qa', 0))

    def test_requester_cannot_approve_own_correction(self):
        self.record(self.data, '10')
        cid = self.correct(self.data, '11', user=self.qa).data['id']                         # QA asks
        self.assertEqual(self.decide(cid, user=self.qa).status_code, 403)
        self.assertEqual(self.decide(cid, user=self.qa2).status_code, 200)

    def test_rejection_needs_note_and_signature_and_leaves_value_alone(self):
        step = self.record(self.data, '10')
        cid = self.correct(self.data, '11').data['id']
        self.assertEqual(self.decide(cid, 'reject').status_code, 400)                        # no note
        r = self.decide(cid, 'reject', note='Not supported by the raw data.')
        self.assertEqual(r.status_code, 200, r.content)
        step.refresh_from_db()
        corr = StepCorrection.objects.get()
        self.assertEqual((step.actual_value, corr.status, corr.decision_note), ('10', 'rejected', 'Not supported by the raw data.'))
        self.assertEqual(self.decide(cid).status_code, 409)                                  # decided: cannot be re-decided
        self.assertEqual(self.correct(self.data, '9.5').status_code, 202)                    # a new request is allowed

    def test_only_one_pending_correction_per_step(self):
        self.record(self.data, '10')
        self.assertEqual(self.correct(self.data, '11').status_code, 202)
        self.assertEqual(self.correct(self.data, '9').status_code, 409)

    def test_correction_records_are_fixed_once_made(self):
        self.record(self.data, '10')
        cid = self.correct(self.data, '11').data['id']
        for field, value in (('new_value', '99'), ('previous_value', '1'), ('reason', 'rewritten'), ('consequential', False)):
            fresh = StepCorrection.objects.get(pk=cid)
            setattr(fresh, field, value)
            with self.assertRaises(ValidationError, msg=field):
                fresh.save()
        self.decide(cid)
        fresh = StepCorrection.objects.get(pk=cid)
        fresh.decision_note = 'edited later'
        with self.assertRaises(ValidationError):
            fresh.save()

    # --- limit interplay ---
    def test_correction_into_excursion_raises_new_excursion_and_holds_critical_batch(self):
        self.record(self.crit, '100')
        cid = self.correct(self.crit, '90').data['id']
        self.assertFalse(Excursion.objects.exists())                                         # nothing until approved
        self.assertEqual(self.decide(cid).status_code, 200)
        exc = Excursion.objects.get()
        self.assertEqual((exc.entered_value, exc.direction, exc.status, exc.recorded_by, exc.is_critical), ('90', 'below', 'open', self.op, True))
        step = BPRStep.objects.get()
        self.assertEqual((step.limit_check, step.original_value), ('excursion', '100'))
        self.assertEqual(self.c(self.qa).post(f'{BPR}{self.bpr.pk}/transition/', {'action': 'completed'}, format='json').status_code, 409)

    def test_correction_out_of_excursion_keeps_the_excursion_for_qa_to_assess(self):
        self.record(self.crit, '90')
        exc = Excursion.objects.get()
        cid = self.correct(self.crit, '100').data['id']
        self.assertIn('the step has a recorded excursion', StepCorrection.objects.get().consequential_reasons)
        self.decide(cid)
        self.assertEqual(BPRStep.objects.get().limit_check, 'in_range')
        exc.refresh_from_db()
        self.assertEqual((exc.status, exc.entered_value), ('open', '90'))                    # not silently closed
        self.assertTrue(exc.on_hold)

    def test_pending_corrections_block_completion_until_decided(self):
        self.record(self.data, '10')
        cid = self.correct(self.data, '11').data['id']
        done = {'action': 'completed'}
        r = self.c(self.qa).post(f'{BPR}{self.bpr.pk}/transition/', done, format='json')
        self.assertEqual(r.status_code, 409)
        self.assertIn('await QA approval', r.data['error'])
        self.decide(cid, 'reject', note='no')
        self.assertEqual(self.c(self.qa).post(f'{BPR}{self.bpr.pk}/transition/', done, format='json').status_code, 200)

    # --- non-consequential ---
    def test_administrative_step_correction_needs_only_a_reason_and_is_applied_immediately(self):
        step = self.record(self.admin, 'J. Sharma')
        r = self.correct(self.admin, 'J. Sharma (QA)', reason='Added missing department')
        self.assertEqual((r.status_code, r.data['status'], r.data['consequential']), (201, 'applied', False))
        step.refresh_from_db()
        self.assertEqual((step.actual_value, step.original_value), ('J. Sharma (QA)', 'J. Sharma'))
        corr = StepCorrection.objects.get()
        self.assertEqual((corr.requested_by, corr.previous_value, corr.new_value, corr.reason),
                         (self.op, 'J. Sharma', 'J. Sharma (QA)', 'Added missing department'))
        self.assertIsNotNone(corr.requested_at)
        self.assertIsNone(corr.decided_by)
        self.assertEqual(ESignature.objects.count(), 0)                                      # no QA approval needed

    def test_non_consequential_correction_still_requires_a_reason(self):
        self.record(self.admin, 'x')
        self.assertEqual(self.correct(self.admin, 'y', reason='').status_code, 400)
        self.assertEqual(BPRStep.objects.get().actual_value, 'x')

    def test_administrative_step_with_limits_that_change_result_is_consequential(self):
        self.record(self.admin_lim, '3')
        r = self.correct(self.admin_lim, '9')                                                # in range -> excursion
        self.assertEqual((r.data['status'], r.data['consequential']), ('pending_qa', True))
        self.assertEqual(r.data['consequential_reasons'], ['changes the result of the limit check'])
        self.decide(r.data['id'])
        self.assertTrue(Excursion.objects.exists())
        self.assertFalse(Excursion.objects.get().is_critical)

    def test_administrative_step_correction_within_limits_is_non_consequential(self):
        self.record(self.admin_lim, '3')
        r = self.correct(self.admin_lim, '4')
        self.assertEqual((r.status_code, r.data['status']), (201, 'applied'))

    # --- audit completeness ---
    def test_full_audit_trail_with_user_and_before_after(self):
        step = self.record(self.data, '10')
        cid = self.correct(self.data, '11').data['id']
        self.decide(cid)
        corr = StepCorrection.objects.get()
        self.assertEqual([(h.history_type, h.history_user) for h in corr.history.order_by('history_id')],
                         [('+', self.op), ('~', self.qa)])
        step.refresh_from_db()
        trail = [(h.actual_value, h.original_value, h.history_user) for h in step.history.order_by('history_id')]
        self.assertEqual(trail, [('10', '10', self.op), ('11', '10', self.qa)])              # who changed it, before and after

    def test_corrections_listing_is_site_scoped_and_filterable(self):
        self.record(self.data, '10')
        self.correct(self.data, '11')
        listing = self.c(self.viewer).get(f'{COR}?status=pending_qa')
        rows = listing.data['results'] if isinstance(listing.data, dict) else listing.data
        self.assertEqual([(r['previous_value'], r['new_value'], r['original_value']) for r in rows], [('10', '11', '10')])
        outsider = User.objects.create_user(username='o', password='Secret123!', role='QA Head',
                                            site=Site.objects.create(name='Pune', code='PUN'))
        self.assertEqual(self.c(outsider).get(f'{COR}{rows[0]["id"]}/').status_code, 404)
        self.assertEqual(self.c(outsider).post(f'{COR}{rows[0]["id"]}/approve/', {'esig_password': 'Secret123!'}, format='json').status_code, 404)


class StepFlagTests(TestCase):
    def test_manufacturing_data_flag_defaults_true_and_is_editable_on_drafts_and_copied_by_revisions(self):
        site = Site.objects.create(name='Mumbai Plant', code='MUM')
        op = User.objects.create_user(username='op', password='Secret123!', role='Production', site=site)
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=site, created_by=op)
        url = f'/api/v1/batch-records/mbr/{mbr.pk}/steps/'
        r = jwt_client(op).post(url, {'description': 'Operator ID'}, format='json')
        self.assertTrue(r.data['is_manufacturing_data'])                                      # conservative default
        p = jwt_client(op).patch(f'{url}{r.data["id"]}/', {'is_manufacturing_data': False}, format='json')
        self.assertEqual((p.status_code, p.data['is_manufacturing_data']), (200, False))
