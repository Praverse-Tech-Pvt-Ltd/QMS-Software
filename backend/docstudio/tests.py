from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from . import mbr_generator, regulatory_triggers
from .stage_library import LIBRARY

User = get_user_model()


class SkeletonTests(SimpleTestCase):
    def test_all_forms_start_with_line_clearance_and_end_with_review(self):
        for form in LIBRARY:
            sk = mbr_generator.build_skeleton('P', form, '100 kg')
            keys = [s['stage_key'] for s in sk['steps']]
            self.assertEqual(keys[0], 'line_clearance', form)
            self.assertEqual(keys[-1], 'batch_review', form)
            self.assertIn('yield_reconciliation', keys)
            self.assertEqual([s['step_number'] for s in sk['steps']], list(range(1, len(keys) + 1)))

    def test_critical_steps_require_esig(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', '1 lakh tabs')
        self.assertTrue(all(s['esig_required'] for s in sk['steps'] if s['is_critical']))

    def test_unknown_form_raises(self):
        with self.assertRaises(mbr_generator.UnknownDosageForm):
            mbr_generator.build_skeleton('P', 'nonsense')

    def test_excluding_stage_adds_warning_and_renumbers(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', 'x', excluded_stage_keys=['coating'])
        self.assertNotIn('coating', [s['stage_key'] for s in sk['steps']])
        self.assertTrue(any('coating' in w.lower() or 'Coating' in w for w in sk['warnings']))

    def test_no_limits_are_invented(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', 'x')
        self.assertTrue(all(s['expected_range'] == '' for s in sk['steps']))

    def test_user_limits_are_carried_through(self):
        sk = mbr_generator.build_skeleton(
            'P', 'oral_solid_tablet', 'x', parameters={'compression': {'expected_range': '95.0-105.0'}})
        comp = next(s for s in sk['steps'] if s['stage_key'] == 'compression')
        self.assertEqual(comp['expected_range'], '95.0-105.0')


class ValidationTests(SimpleTestCase):
    def test_missing_yield_and_batch_size_block(self):
        sk = mbr_generator.build_skeleton('P', 'api_synthesis', '')
        res = mbr_generator.validate_skeleton(sk, None, '')
        self.assertTrue(any('Batch size' in b for b in res['blocking']))
        self.assertTrue(any('Theoretical yield' in b for b in res['blocking']))
        self.assertTrue(any('formula' in b for b in res['blocking']))

    def test_complete_mbr_has_no_blocking_but_ipqc_advisory(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', '100 kg')
        res = mbr_generator.validate_skeleton(sk, 100, 'actual/theoretical*100')
        self.assertEqual(res['blocking'], [])
        self.assertTrue(res['advisory'])

    def test_removed_mandatory_stage_blocks(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', '100 kg')
        sk['steps'] = [s for s in sk['steps'] if s['stage_key'] != 'line_clearance']
        res = mbr_generator.validate_skeleton(sk, 100, 'f')
        self.assertTrue(any('line_clearance' in b for b in res['blocking']))

    def test_critical_without_esig_blocks(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', '100 kg')
        next(s for s in sk['steps'] if s['is_critical'])['esig_required'] = False
        res = mbr_generator.validate_skeleton(sk, 100, 'f')
        self.assertTrue(any('e-signature' in b for b in res['blocking']))


class TriggerTests(SimpleTestCase):
    def test_site_change_flags_high(self):
        res = regulatory_triggers.evaluate({'site_change': True})
        self.assertEqual(res['triggers'][0]['id'], 'RT-001')
        self.assertIn('Regulatory Affairs to confirm', res['triggers'][0]['disposition'])

    def test_like_for_like_equipment_is_low(self):
        res = regulatory_triggers.evaluate({
            'change_type': 'equipment', 'equipment_different_principle': False, 'affects_registered_process': True})
        self.assertEqual([t['id'] for t in res['triggers']], ['RT-003'])

    def test_no_facts_no_triggers(self):
        self.assertEqual(regulatory_triggers.evaluate({})['triggers'], [])

    def test_sorted_high_first(self):
        res = regulatory_triggers.evaluate({'spec_tightened': True, 'spec_loosened': True})
        self.assertEqual([t['risk'] for t in res['triggers']], ['high', 'medium'])

    def test_ruleset_flagged_unreviewed(self):
        self.assertFalse(regulatory_triggers.evaluate({})['status']['expert_reviewed'])


class DocStudioAPITests(TestCase):
    def setUp(self):
        from accounts.models import Site
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(username='dsuser', password='Secret123!', role='Production', site=self.site)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_requires_auth(self):
        anon = APIClient()
        self.assertIn(anon.get('/api/v1/docstudio/stage-library/').status_code, (401, 403))

    def test_stage_library_lists_forms(self):
        r = self.client.get('/api/v1/docstudio/stage-library/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data['forms']), len(LIBRARY))

    def test_skeleton_endpoint(self):
        r = self.client.post('/api/v1/docstudio/mbr/skeleton/', {
            'product': 'Metformin 500 mg', 'dosage_form': 'oral_solid_tablet', 'batch_size': '200 kg'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('blocking', r.data['validation'])

    def test_create_blocked_when_incomplete(self):
        r = self.client.post('/api/v1/docstudio/mbr/create/', {
            'product': 'X', 'dosage_form': 'oral_solid_tablet', 'version': '1.0'}, format='json')
        self.assertEqual(r.status_code, 422)

    def test_create_persists_draft_mbr_and_rejects_duplicate(self):
        payload = {'product': 'Metformin 500 mg', 'dosage_form': 'oral_solid_tablet', 'version': '1.0',
                   'batch_size': '200 kg', 'theoretical_yield': 200, 'yield_formula': 'actual/theoretical*100'}
        r = self.client.post('/api/v1/docstudio/mbr/create/', payload, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        from batch_records.models import MasterBatchRecord
        mbr = MasterBatchRecord.objects.get(product='Metformin 500 mg', version='1.0')
        self.assertEqual(mbr.status, 'draft')
        self.assertEqual(mbr.steps.count(), r.data['steps'])
        self.assertEqual(self.client.post('/api/v1/docstudio/mbr/create/', payload, format='json').status_code, 409)

    def test_triggers_endpoint(self):
        r = self.client.post('/api/v1/docstudio/regulatory-triggers/', {'site_change': True}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['triggers'][0]['id'], 'RT-001')


class ReviewFixTests(TestCase):
    """WP1 review fixes: golden rules 5/6, input validation (400 not 500), 'not held is not zero'."""

    def setUp(self):
        from accounts.models import Site
        self.site_a = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.site_b = Site.objects.create(name='Pune Plant', code='PUN')
        self.user_a = User.objects.create_user(username='a', password='Secret123!', role='QA', site=self.site_a)
        self.user_b = User.objects.create_user(username='b', password='Secret123!', role='QA', site=self.site_b)
        self.client = APIClient(raise_request_exception=False)
        self.client.force_authenticate(self.user_a)
        self.payload = {'product': 'Metformin 500 mg', 'dosage_form': 'oral_solid_tablet', 'version': '1.0',
                        'batch_size': '200 kg', 'theoretical_yield': 200, 'yield_formula': 'actual/theoretical*100'}

    def post(self, extra=None, url='/api/v1/docstudio/mbr/create/', client=None):
        return (client or self.client).post(url, dict(self.payload, **(extra or {})), format='json')

    # rules 5 and 6
    def test_create_sets_site_and_users_from_server(self):
        from batch_records.models import MasterBatchRecord
        r = self.post({'site': self.site_b.pk, 'created_by': self.user_b.pk})
        self.assertEqual(r.status_code, 201, r.data)
        mbr = MasterBatchRecord.objects.get(pk=r.data['id'])
        self.assertEqual(mbr.site, self.site_a)
        self.assertEqual(mbr.created_by, self.user_a)
        self.assertEqual(mbr.modified_by, self.user_a)

    def test_created_mbr_visible_to_own_site_only(self):
        r = self.post()
        self.assertEqual(r.status_code, 201, r.data)
        own = self.client.get('/api/v1/batch-records/mbr/')
        other = APIClient()
        other.force_authenticate(self.user_b)
        theirs = other.get('/api/v1/batch-records/mbr/')

        def ids(resp):
            rows = resp.data['results'] if isinstance(resp.data, dict) else resp.data
            return [str(x['id']) for x in rows]
        self.assertIn(r.data['id'], ids(own))
        self.assertNotIn(r.data['id'], ids(theirs))

    def test_duplicate_is_per_site(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(self.post().status_code, 409)
        other = APIClient(raise_request_exception=False)
        other.force_authenticate(self.user_b)
        # same product+version at another site is allowed; each plant numbers its own MBRs
        self.assertEqual(self.post(client=other).status_code, 201)
        self.assertEqual(self.post(client=other).status_code, 409)

    def test_user_without_a_site_cannot_create(self):
        nosite = User.objects.create_user(username='n', password='Secret123!', role='QA')
        c = APIClient(raise_request_exception=False)
        c.force_authenticate(nosite)
        r = self.post(client=c)
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn('no site', str(r.data['site']))
        from batch_records.models import MasterBatchRecord
        self.assertFalse(MasterBatchRecord.objects.exists())

    # validation
    def test_bad_yield_values_are_rejected_not_500(self):
        for bad in ('abc', 0, -5, True, 'NaN', 1e12, 1.2345, [1]):
            r = self.post({'theoretical_yield': bad})
            self.assertEqual(r.status_code, 422, (bad, r.status_code))

    def test_good_yield_accepted(self):
        self.assertEqual(self.post({'theoretical_yield': '199.5'}).status_code, 201)

    def test_bad_shapes_return_400(self):
        for extra in ({'parameters': 'x'}, {'parameters': {'compression': 'x'}}, {'parameters': {'compression': {'notes': 5}}},
                      {'excluded_stage_keys': 'coating'}, {'excluded_stage_keys': [1]}, {'dosage_form': ['x']},
                      {'product': 5}, {'version': 'v' * 21}, {'version': 1}, {'batch_size': [1]}, {'yield_formula': 5}):
            r = self.post(extra)
            self.assertIn(r.status_code, (400, 422), (extra, r.status_code))
            self.assertNotEqual(r.status_code, 500, extra)

    def test_unknown_stage_keys_rejected(self):
        self.assertEqual(self.post({'parameters': {'compresion': {'expected_range': '1-2'}}}).status_code, 400)
        self.assertEqual(self.post({'excluded_stage_keys': ['coatng']}).status_code, 400)

    def test_non_object_bodies_return_400(self):
        for url in ('/api/v1/docstudio/mbr/create/', '/api/v1/docstudio/mbr/skeleton/', '/api/v1/docstudio/regulatory-triggers/'):
            self.assertEqual(self.client.post(url, [1], format='json').status_code, 400, url)

    # not held is not zero
    def test_triggers_report_basis_and_never_imply_all_clear(self):
        res = self.client.post('/api/v1/docstudio/regulatory-triggers/', {}, format='json').data
        self.assertEqual(res['triggers'], [])
        self.assertIn('site_change', res['basis']['facts_not_supplied'])
        self.assertEqual(res['basis']['facts_supplied'], [])
        self.assertIn('not confirmation', res['basis']['note'])

    def test_triggers_basis_lists_supplied_and_ignored(self):
        res = self.client.post('/api/v1/docstudio/regulatory-triggers/',
                               {'site_change': True, 'bogus': 1}, format='json').data
        self.assertEqual(res['triggers'][0]['id'], 'RT-001')
        self.assertEqual(res['basis']['facts_supplied'], ['site_change'])
        self.assertEqual(res['basis']['facts_ignored'], ['bogus'])
        self.assertNotIn('site_change', res['basis']['facts_not_supplied'])

    def test_string_boolean_fact_rejected(self):
        r = self.client.post('/api/v1/docstudio/regulatory-triggers/', {'site_change': 'true'}, format='json')
        self.assertEqual(r.status_code, 400)


class DispensingStageTests(SimpleTestCase):
    """Approvals #3: dispensing exists in API and sterile templates with the approved record fields."""

    REQUIRED_FIELDS = ['Material name / code', 'Material lot / AR number', 'Release / expiry / retest status',
                       'Target quantity', 'Actual quantity', 'Tolerance', 'Equipment / balance ID and status',
                       'Line clearance confirmed', 'Dispensed by', 'Independently verified by', 'Reconciliation']

    def test_every_form_has_dispensing_right_after_line_clearance(self):
        for form in LIBRARY:
            keys = [s['stage_key'] for s in mbr_generator.build_skeleton('P', form, '1 kg')['steps']]
            self.assertEqual(keys[:2], ['line_clearance', 'dispensing'], form)

    def test_api_and_sterile_dispensing_capture_approved_fields_and_are_critical(self):
        for form in ('api_synthesis', 'sterile_injectable_aseptic'):
            step = next(s for s in mbr_generator.build_skeleton('P', form, '1 kg')['steps'] if s['stage_key'] == 'dispensing')
            for field in self.REQUIRED_FIELDS:
                self.assertIn(field, step['records'], (form, field))
            self.assertTrue(step['is_critical'] and step['esig_required'], form)

    def test_removing_dispensing_now_blocks_api_and_sterile(self):
        for form in ('api_synthesis', 'sterile_injectable_aseptic'):
            sk = mbr_generator.build_skeleton('P', form, '1 kg', excluded_stage_keys=['dispensing'])
            res = mbr_generator.validate_skeleton(sk, 1, 'f')
            self.assertTrue(any('dispensing' in b for b in res['blocking']), form)

    def test_library_still_flagged_expert_unreviewed(self):
        from .stage_library import LIBRARY_STATUS
        self.assertFalse(LIBRARY_STATUS['expert_reviewed'])


class NumericLimitTests(SimpleTestCase):
    """Excursion detection needs machine-checkable limits; they come only from the user, never from the library."""

    def test_user_supplied_numeric_limits_are_carried_through(self):
        sk = mbr_generator.build_skeleton(
            'P', 'oral_solid_tablet', 'x',
            parameters={'compression': {'expected_range': '95-105', 'lower_limit': '95', 'upper_limit': 105}})
        comp = next(s for s in sk['steps'] if s['stage_key'] == 'compression')
        self.assertEqual((comp['lower_limit'], comp['upper_limit']), ('95', '105'))

    def test_no_numeric_limits_are_invented(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', 'x')
        self.assertTrue(all(s['lower_limit'] == '' and s['upper_limit'] == '' for s in sk['steps']))

    def test_bad_limits_rejected(self):
        for bad in ({'lower_limit': 'abc'}, {'lower_limit': True}, {'upper_limit': 'NaN'}, {'lower_limit': '1.00001'},
                    {'lower_limit': '9', 'upper_limit': '3'}, {'lower_limit': [1]}):
            with self.assertRaises(mbr_generator.InvalidInput, msg=str(bad)):
                mbr_generator.build_skeleton('P', 'oral_solid_tablet', 'x', parameters={'compression': bad})

    def test_numeric_limit_satisfies_the_ipqc_advisory(self):
        sk = mbr_generator.build_skeleton('P', 'oral_solid_tablet', '1', parameters={'compression': {'lower_limit': '1'}})
        res = mbr_generator.validate_skeleton(sk, 1, 'f')
        self.assertFalse(any('Compression' in a for a in res['advisory']))


class NumericLimitPersistenceTests(TestCase):
    def test_created_mbr_steps_carry_the_limits(self):
        from batch_records.models import MasterBatchRecord
        from accounts.models import Site
        user = User.objects.create_user(username='p', password='Secret123!', role='Production', site=Site.objects.create(name='M', code='M1'))
        client = APIClient(raise_request_exception=False)
        client.force_authenticate(user)
        r = client.post('/api/v1/docstudio/mbr/create/', {
            'product': 'Metformin', 'dosage_form': 'oral_solid_tablet', 'version': '1.0', 'batch_size': '1',
            'theoretical_yield': 1, 'yield_formula': 'f',
            'parameters': {'compression': {'lower_limit': '95', 'upper_limit': '105'}}}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        mbr = MasterBatchRecord.objects.get(pk=r.data['id'])
        comp = [s for s in mbr.steps.all() if 'Compression' in s.description][0]
        self.assertEqual((str(comp.lower_limit), str(comp.upper_limit)), ('95.0000', '105.0000'))
        others = [s for s in mbr.steps.all() if s.pk != comp.pk]
        self.assertTrue(all(s.lower_limit is None and s.upper_limit is None for s in others))
