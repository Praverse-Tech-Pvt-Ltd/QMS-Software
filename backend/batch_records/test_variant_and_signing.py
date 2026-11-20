from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Site
from batch_records.models import BatchProductionRecord, BPRStep, MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client
from quality.models import ChangeControl
from shared.models import ESignature

User = get_user_model()
BASE = '/api/v1/batch-records/mbr/'
BPR = '/api/v1/batch-records/bpr/'


class VariantIdentifierTests(TestCase):
    """Approvals #4: uniqueness is per site + product + version + variant."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.other = Site.objects.create(name='Pune Plant', code='PUN')
        self.op = User.objects.create_user(username='op', password='Secret123!', role='Production', site=self.site)

    def make(self, site=None, variant='', version='1', product='Metformin'):
        return MasterBatchRecord.objects.create(product=product, version=version, variant=variant, site=site, created_by=self.op)

    def test_variant_defaults_to_empty_and_existing_behaviour_is_unchanged(self):
        self.assertEqual(self.make(self.site).variant, '')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(self.site)                                           # same product+version+no variant: still a duplicate

    def test_same_product_and_version_with_different_variants_is_allowed(self):
        self.make(self.site, '500 mg')
        self.make(self.site, '850 mg')
        self.make(self.site, '')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(self.site, '500 mg')

    def test_variant_is_per_site(self):
        self.make(self.site, '500 mg')
        self.make(self.other, '500 mg')                                    # another plant may use the same designation

    def test_site_less_mbrs_stay_unique_per_variant(self):
        self.make(None, '500 mg')
        self.make(None, '850 mg')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(None, '500 mg')

    def test_api_create_accepts_variant_and_checks_duplicates_with_it(self):
        c = jwt_client(self.op)
        body = {'product': 'Metformin', 'version': '1', 'variant': '500 mg'}
        r = c.post(BASE, body, format='json')
        self.assertEqual((r.status_code, r.data['variant']), (201, '500 mg'))
        self.assertEqual(c.post(BASE, body, format='json').status_code, 400)
        self.assertEqual(c.post(BASE, dict(body, variant='850 mg'), format='json').status_code, 201)
        self.assertEqual(c.post(BASE, {'product': 'Metformin', 'version': '1'}, format='json').status_code, 201)   # no variant
        self.assertEqual(c.post(BASE, dict(body, version='2', variant='x' * 51), format='json').status_code, 400)

    def test_variant_is_locked_after_draft_and_editable_before(self):
        mbr = self.make(self.site, '500 mg')
        c = jwt_client(self.op)
        self.assertEqual(c.patch(f'{BASE}{mbr.pk}/', {'variant': '500 mg ER'}, format='json').status_code, 200)
        MasterBatchRecord.objects.filter(pk=mbr.pk).update(status='approved')
        self.assertEqual(c.patch(f'{BASE}{mbr.pk}/', {'variant': 'other'}, format='json').status_code, 409)

    def test_revision_keeps_the_variant(self):
        mbr = self.make(self.site, '500 mg')
        MasterBatchRecord.objects.filter(pk=mbr.pk).update(status='effective')
        cc = ChangeControl.objects.create(title='t', description='d', justification='j', department='P', initiator=self.op)
        r = jwt_client(self.op).post(f'{BASE}{mbr.pk}/revise/', {
            'new_version': '2', 'revision_reason': 'r', 'impact_assessment': 'a', 'change_control': cc.pk}, format='json')
        self.assertEqual((r.status_code, r.data['variant']), (201, '500 mg'))
        self.make(self.site, '850 mg', version='3')                         # a sibling variant does not block version 3
        again = jwt_client(self.op).post(f'{BASE}{r.data["id"]}/revise/', {
            'new_version': '1', 'revision_reason': 'r', 'impact_assessment': 'a', 'change_control': cc.pk}, format='json')
        self.assertIn(again.status_code, (400, 409))                        # (500 mg, version 1) already exists

    def test_docstudio_create_takes_a_variant(self):
        c = APIClient(raise_request_exception=False)
        c.force_authenticate(self.op)
        body = {'product': 'Metformin', 'dosage_form': 'oral_solid_tablet', 'version': '1.0', 'variant': '500 mg',
                'batch_size': '1', 'theoretical_yield': 1, 'yield_formula': 'f'}
        r = c.post('/api/v1/docstudio/mbr/create/', body, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(MasterBatchRecord.objects.get(pk=r.data['id']).variant, '500 mg')
        self.assertEqual(c.post('/api/v1/docstudio/mbr/create/', body, format='json').status_code, 409)
        self.assertEqual(c.post('/api/v1/docstudio/mbr/create/', dict(body, variant='850 mg'), format='json').status_code, 201)
        self.assertEqual(c.post('/api/v1/docstudio/mbr/create/', dict(body, variant=5), format='json').status_code, 400)


class EffectiveLifecycleTests(TestCase):
    """Approved decisions: approved and effective are separate; nothing existing is promoted silently."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        mk = lambda n, r: User.objects.create_user(username=n, password='Secret123!', role=r, site=self.site)  # noqa: E731
        self.op, self.qa, self.head = mk('op', 'Production'), mk('qa', 'QA Manager'), mk('head', 'QA Head')

    def mbr(self, status, version='1', variant=''):
        return MasterBatchRecord.objects.create(
            product='Metformin', version=version, variant=variant, site=self.site, created_by=self.op, status=status)

    def test_an_already_approved_mbr_stays_approved_and_cannot_start_batches_until_the_qa_head_acts(self):
        mbr = self.mbr('approved')
        r = jwt_client(self.op).post(BPR, {'mbr': str(mbr.pk), 'batch_number': 'B1', 'manufacture_date': '2026-01-01'}, format='json')
        self.assertEqual(r.status_code, 400)
        final = jwt_client(self.head).post(f'{BASE}{mbr.pk}/transition/', {'action': 'effective', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(final.status_code, 200, final.content)
        r = jwt_client(self.op).post(BPR, {'mbr': str(mbr.pk), 'batch_number': 'B1', 'manufacture_date': '2026-01-01'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)

    def test_obsolete_stays_obsolete_readable_and_unusable(self):
        old = self.mbr('obsolete')
        c = jwt_client(self.op)
        self.assertEqual(c.get(f'{BASE}{old.pk}/').status_code, 200)                              # accessible for history
        self.assertEqual(c.post(BPR, {'mbr': str(old.pk), 'batch_number': 'B1', 'manufacture_date': '2026-01-01'}, format='json').status_code, 400)
        for action in ('approved', 'effective', 'superseded', 'obsolete'):
            r = jwt_client(self.head).post(f'{BASE}{old.pk}/transition/', {'action': action, 'esig_password': 'Secret123!'}, format='json')
            self.assertEqual(r.status_code, 400, action)                                           # no way out of (or into) obsolete
        old.refresh_from_db()
        self.assertEqual(old.status, 'obsolete')
        self.assertEqual(c.patch(f'{BASE}{old.pk}/', {'description': 'x'}, format='json').status_code, 409)

    def test_there_is_no_withdrawal(self):
        mbr = self.mbr('effective')
        for action in ('withdrawn', 'obsolete'):
            r = jwt_client(self.head).post(f'{BASE}{mbr.pk}/transition/', {'action': action, 'esig_password': 'Secret123!'}, format='json')
            self.assertEqual(r.status_code, 400, action)
        self.assertEqual(MasterBatchRecord.objects.get().status, 'effective')

    def test_database_allows_only_one_effective_version_per_product_and_variant(self):
        self.mbr('effective', '1')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.mbr('effective', '2')
        self.mbr('effective', '3', variant='850 mg')                                             # other variant: fine
        self.mbr('superseded', '4')                                                               # history rows: fine

    def test_effective_date_is_set_by_the_server_and_then_fixed(self):
        mbr = self.mbr('approved')
        jwt_client(self.head).post(f'{BASE}{mbr.pk}/transition/', {'action': 'effective', 'esig_password': 'Secret123!',
                                                                    'effective_at': '2001-01-01T00:00:00Z'}, format='json')
        mbr.refresh_from_db()
        self.assertGreater(mbr.effective_at.year, 2020)
        from django.core.exceptions import ValidationError
        mbr.effective_at = None
        with self.assertRaises(ValidationError):
            mbr.save()

    def test_final_approval_is_audited_with_user_and_signature(self):
        from core.models import AuditLog
        mbr = self.mbr('approved')
        jwt_client(self.head).post(f'{BASE}{mbr.pk}/transition/', {'action': 'effective', 'esig_password': 'Secret123!', 'reason': 'Go live'}, format='json')
        sig = ESignature.objects.get(record_id=str(mbr.pk))
        log = AuditLog.objects.get(object_id=str(mbr.pk))
        self.assertEqual((sig.action, sig.user, log.user, log.action, log.reason), ('effective', self.head, self.head, 'APPROVE', 'Go live'))
        self.assertEqual(log.changes['esignature_id'], sig.pk)
        self.assertEqual(mbr.history.first().history_user, self.head)

    def test_unsigned_approvals_report_covers_both_stages(self):
        from shared.management.commands.report_unsigned_approvals import build_report
        a, e = self.mbr('approved', '1'), self.mbr('effective', '2', variant='B')
        ids = {r['record_id'] for r in build_report('batch_records') if r['model'] == 'MasterBatchRecord'}
        self.assertEqual(ids, {str(a.pk), str(e.pk)})


class StepSigningTests(TestCase):
    """Steps the template marks esig_required are e-signed by the person recording the value."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.op = User.objects.create_user(username='op', password='Secret123!', role='Production', site=self.site)
        self.mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.op)
        self.signed = MBRStep.objects.create(mbr=self.mbr, step_number=1, description='Line clearance', is_critical=True, esig_required=True)
        self.signed_limited = MBRStep.objects.create(mbr=self.mbr, step_number=2, description='Force', is_critical=True,
                                                     esig_required=True, lower_limit='95', upper_limit='105')
        self.plain = MBRStep.objects.create(mbr=self.mbr, step_number=3, description='Note')
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='effective')
        self.bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.op, status='in_progress')

    def record(self, step, value, **extra):
        return jwt_client(self.op).patch(f'{BPR}{self.bpr.pk}/steps/{step.pk}/', dict({'actual_value': value}, **extra), format='json')

    def test_signed_step_needs_the_password_and_records_nothing_without_it(self):
        for extra in ({}, {'esig_password': ''}, {'esig_password': 'wrong'}):
            r = self.record(self.signed, 'done', **extra)
            self.assertEqual(r.status_code, 400, extra)
            self.assertIn('esig_password', r.data)
        self.assertEqual((BPRStep.objects.count(), ESignature.objects.count()), (0, 0))

    def test_correct_password_stores_a_signature_linked_to_the_step(self):
        r = self.record(self.signed, 'done', esig_password='Secret123!')
        self.assertEqual(r.status_code, 201, r.content)
        step, sig = BPRStep.objects.get(), ESignature.objects.get()
        self.assertEqual(step.esignature, sig)
        self.assertEqual((sig.user, sig.record_type, sig.record_id, sig.action), (self.op, 'BPRStep', str(step.pk), 'recorded'))
        self.assertIn('done', sig.meaning)
        self.assertIn('B1', sig.meaning)
        self.assertNotIn('Secret123!', sig.meaning + sig.password_hash)
        self.assertEqual((r.data['signed'], r.data['esignature']), (True, sig.pk))
        self.assertEqual(step.history.order_by('history_id').last().esignature_id, sig.pk)         # the link is in history

    def test_unsigned_step_does_not_need_a_password_and_has_no_signature(self):
        r = self.record(self.plain, 'noted')
        self.assertEqual((r.status_code, r.data['signed'], r.data['esignature']), (201, False, None))
        self.assertEqual(ESignature.objects.count(), 0)

    def test_value_problems_are_reported_before_the_password_is_needed(self):
        r = self.record(self.signed_limited, 'abc')                                                  # not a number, no password
        self.assertEqual(r.status_code, 400)
        self.assertIn('actual_value', r.data)

    def test_excursion_on_a_signed_step_is_still_flagged_and_signed(self):
        from batch_records.models import Excursion
        r = self.record(self.signed_limited, '90', esig_password='Secret123!')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.data['on_hold'])
        self.assertEqual((Excursion.objects.count(), ESignature.objects.count()), (1, 1))

    def test_signature_is_not_created_when_the_step_is_refused(self):
        BatchProductionRecord.objects.filter(pk=self.bpr.pk).update(status='issued')
        self.assertEqual(self.record(self.signed, 'x', esig_password='Secret123!').status_code, 409)
        self.assertEqual(ESignature.objects.count(), 0)
        BatchProductionRecord.objects.filter(pk=self.bpr.pk).update(status='in_progress')
        self.assertEqual(self.record(self.signed, 'x', esig_password='Secret123!').status_code, 201)
        self.assertEqual(self.record(self.signed, 'y', esig_password='Secret123!').status_code, 409)   # already recorded
        self.assertEqual(ESignature.objects.count(), 1)

    def test_listing_shows_which_steps_were_signed(self):
        self.record(self.signed, 'done', esig_password='Secret123!')
        rows = {r['step_number']: r for r in jwt_client(self.op).get(f'{BPR}{self.bpr.pk}/steps/').data['steps']}
        self.assertTrue(rows[1]['result']['signed'])
        self.assertIsNone(rows[2]['result'])
