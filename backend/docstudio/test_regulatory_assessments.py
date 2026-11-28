from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from accounts.models import Site
from batch_records.tests import jwt_client
from core.models import AuditLog
from docstudio.models import RegulatoryAssessment
from quality.models import ChangeControl
from shared.models import ESignature

User = get_user_model()
URL = '/api/v1/docstudio/regulatory-assessments/'
RA = 'Regulatory Affairs'


class RegulatoryAssessmentTests(TestCase):
    """Approvals #13: the engine only identifies potential impacts; Regulatory Affairs confirms/overrides, signed."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        mk = lambda name, role: User.objects.create_user(username=name, password='Secret123!', role=role, site=self.site)  # noqa: E731
        self.ra, self.ra2 = mk('ra', RA), mk('ra2', RA)
        self.op, self.qa, self.viewer = mk('op', 'Production'), mk('qa', 'QA Manager'), mk('view', 'Viewer')
        self.body = {'title': 'New manufacturing site for Metformin', 'description': 'Transfer to Plant B',
                     'facts': {'site_change': True, 'change_type': 'site'}}

    def c(self, user=None):
        return jwt_client(user or self.op)

    def submit(self, user=None, **over):
        return self.c(user).post(URL, dict(self.body, **over), format='json')

    def decide(self, aid, verb, user=None, **body):
        return self.c(user or self.ra).post(f'{URL}{aid}/{verb}/', dict({'esig_password': 'Secret123!'}, **body), format='json')

    # --- submitting: the engine's output is retained as a snapshot ---
    def test_submit_runs_engine_and_retains_what_it_said(self):
        r = self.submit()
        self.assertEqual(r.status_code, 201, r.content)
        a = RegulatoryAssessment.objects.get()
        self.assertEqual((a.status, a.created_by, a.site, a.no_rule_matched), ('pending_ra', self.op, self.site, False))
        self.assertEqual(a.facts, self.body['facts'])
        self.assertEqual(a.triggers[0]['id'], 'RT-001')
        self.assertIn('Regulatory Affairs to confirm', a.triggers[0]['disposition'])
        self.assertEqual((a.ruleset_version, a.ruleset_expert_reviewed), ('0.1-draft', False))
        self.assertIn('site_change', a.basis['facts_supplied'])
        self.assertIn('potential impacts only', a.engine_statement)

    def test_no_rule_matched_keeps_the_warning_in_the_record(self):
        r = self.submit(facts={'spec_tightened': False, 'change_type': 'document'})
        self.assertEqual(r.status_code, 201, r.content)
        a = RegulatoryAssessment.objects.get()
        self.assertTrue(a.no_rule_matched)
        self.assertEqual(a.triggers, [])
        self.assertIn('No rule matched', a.engine_statement)
        self.assertIn('not confirmation that no filing is required', a.engine_statement)
        self.assertEqual(r.data['status'], 'pending_ra')                       # still needs Regulatory Affairs

    def test_submission_validation(self):
        bad = [{'title': ' '}, {'facts': {}}, {'facts': {'unknown_only': True}}, {'facts': {'site_change': 'true'}},
               {'facts': [1]}, {'change_control': 99999}, {'title': 'x' * 201}]
        for over in bad:
            self.assertEqual(self.submit(**over).status_code, 400, over)
        self.assertFalse(RegulatoryAssessment.objects.exists())
        self.assertEqual(self.c().post(URL, {'title': 'no facts'}, format='json').status_code, 400)

    def test_change_control_link_is_optional(self):
        cc = ChangeControl.objects.create(title='t', description='d', justification='j', department='P', initiator=self.op)
        r = self.submit(change_control=cc.pk)
        self.assertEqual((r.status_code, r.data['change_control_ref']), (201, cc.cc_id))

    def test_who_may_submit_and_read(self):
        self.assertEqual(self.submit(self.viewer).status_code, 403)
        for user in (self.op, self.qa, self.ra):
            self.assertEqual(self.submit(user, title=f'by {user.role}').status_code, 201, user.role)
        rows = self.c(self.viewer).get(URL)                                       # everyone signed in may read
        data = rows.data['results'] if isinstance(rows.data, dict) else rows.data
        self.assertEqual(len(data), 3)

    # --- the decision ---
    def test_only_regulatory_affairs_decides(self):
        aid = self.submit().data['id']
        for user in (self.op, self.qa, self.viewer):
            for verb in ('confirm', 'override'):
                r = self.decide(aid, verb, user=user, reason='x', final_determination='y')
                self.assertEqual(r.status_code, 403, (user.role, verb))
        self.assertEqual(RegulatoryAssessment.objects.get().status, 'pending_ra')

    def test_confirm_needs_reason_and_signature_and_records_the_decision(self):
        aid = self.submit().data['id']
        self.assertEqual(self.decide(aid, 'confirm').status_code, 400)                       # no reason
        self.assertEqual(self.decide(aid, 'confirm', reason='  ').status_code, 400)
        self.assertEqual(self.decide(aid, 'confirm', reason='ok', esig_password='wrong').status_code, 400)
        self.assertEqual(self.c(self.ra).post(f'{URL}{aid}/confirm/', {'reason': 'ok'}, format='json').status_code, 400)  # no password
        self.assertEqual((RegulatoryAssessment.objects.get().status, ESignature.objects.count()), ('pending_ra', 0))
        r = self.decide(aid, 'confirm', reason='PAS required for the new site; per FDA guidance.', final_determination='PAS')
        self.assertEqual(r.status_code, 200, r.content)
        a = RegulatoryAssessment.objects.get()
        self.assertEqual((a.status, a.decided_by, a.decision_reason, a.final_determination),
                         ('confirmed', self.ra, 'PAS required for the new site; per FDA guidance.', 'PAS'))
        self.assertIsNotNone(a.decided_at)
        sig = ESignature.objects.get()
        self.assertEqual((sig.record_type, sig.record_id, sig.action, sig.user), ('RegulatoryAssessment', str(a.pk), 'confirmed', self.ra))
        log = AuditLog.objects.get(object_id=str(a.pk))
        self.assertEqual((log.changes['status'], log.changes['esignature_id']), ({'old': 'pending_ra', 'new': 'confirmed'}, sig.pk))
        self.assertEqual(log.reason, a.decision_reason)

    def test_override_needs_reason_and_final_determination(self):
        aid = self.submit().data['id']
        self.assertEqual(self.decide(aid, 'override', reason='Rule too strict here').status_code, 400)       # no determination
        self.assertEqual(self.decide(aid, 'override', final_determination='CBE-30').status_code, 400)        # no reason
        r = self.decide(aid, 'override', reason='Same site group; already approved.', final_determination='Annual report only')
        self.assertEqual(r.status_code, 200, r.content)
        a = RegulatoryAssessment.objects.get()
        self.assertEqual((a.status, a.final_determination), ('overridden', 'Annual report only'))
        self.assertEqual(a.triggers[0]['id'], 'RT-001')                       # what the engine said is untouched
        self.assertEqual(a.facts, self.body['facts'])

    def test_override_of_a_no_match_is_possible_and_confirming_it_is_a_signed_human_statement(self):
        aid = self.submit(facts={'spec_tightened': False}).data['id']
        self.assertEqual(self.decide(aid, 'confirm', reason='No filing needed: editorial change only.').status_code, 200)
        aid2 = self.submit(title='second', facts={'spec_tightened': False}).data['id']
        r = self.decide(aid2, 'override', reason='Affects registered spec.', final_determination='Type IB variation')
        self.assertEqual(r.status_code, 200)

    def test_decided_assessment_cannot_be_decided_again_or_rewritten(self):
        aid = self.submit().data['id']
        self.decide(aid, 'confirm', reason='first')
        self.assertEqual(self.decide(aid, 'override', user=self.ra2, reason='again', final_determination='x').status_code, 409)
        for field, value in (('decision_reason', 'edited'), ('final_determination', 'edited'), ('decided_by', self.ra2)):
            fresh = RegulatoryAssessment.objects.get(pk=aid)
            setattr(fresh, field, value)
            with self.assertRaises(ValidationError, msg=field):
                fresh.save()

    def test_engine_snapshot_can_never_be_edited(self):
        aid = self.submit().data['id']
        for field, value in (('triggers', []), ('facts', {'x': 1}), ('no_rule_matched', True), ('ruleset_version', '9'),
                             ('engine_statement', 'all clear'), ('title', 'other')):
            fresh = RegulatoryAssessment.objects.get(pk=aid)
            setattr(fresh, field, value)
            with self.assertRaises(ValidationError, msg=field):
                fresh.save()

    def test_a_stored_assessment_is_not_changed_when_the_ruleset_changes_later(self):
        from unittest import mock
        from docstudio import regulatory_triggers
        aid = self.submit().data['id']
        with mock.patch.object(regulatory_triggers, 'RULES', []):
            again = self.submit(title='later')
        self.assertTrue(again.data['no_rule_matched'])                         # the new run sees the changed rules
        self.assertEqual(RegulatoryAssessment.objects.get(pk=aid).triggers[0]['id'], 'RT-001')   # the old record keeps its own

    # --- audit, scope, no API writes ---
    def test_history_records_creator_and_decider(self):
        aid = self.submit().data['id']
        self.decide(aid, 'confirm', reason='ok')
        a = RegulatoryAssessment.objects.get()
        self.assertEqual([(h.history_type, h.history_user) for h in a.history.order_by('history_id')], [('+', self.op), ('~', self.ra)])

    def test_site_scoped(self):
        aid = self.submit().data['id']
        other_site = Site.objects.create(name='Pune Plant', code='PUN')
        outsider = User.objects.create_user(username='o', password='Secret123!', role=RA, site=other_site)
        self.assertEqual(self.c(outsider).get(f'{URL}{aid}/').status_code, 404)
        self.assertEqual(self.decide(aid, 'confirm', user=outsider, reason='x').status_code, 404)
        rows = self.c(outsider).get(URL)
        self.assertEqual(len(rows.data['results'] if isinstance(rows.data, dict) else rows.data), 0)

    def test_records_cannot_be_edited_or_deleted_through_the_api(self):
        aid = self.submit().data['id']
        self.assertEqual(self.c(self.ra).patch(f'{URL}{aid}/', {'title': 'x'}, format='json').status_code, 405)
        self.assertEqual(self.c(self.ra).delete(f'{URL}{aid}/').status_code, 405)
        with self.assertRaises(NotImplementedError):
            RegulatoryAssessment.objects.get(pk=aid).delete()

    def test_stateless_trigger_endpoint_still_works_and_stores_nothing(self):
        r = self.c().post('/api/v1/docstudio/regulatory-triggers/', {'site_change': True}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(RegulatoryAssessment.objects.exists())

    def test_filter_by_status(self):
        a1 = self.submit().data['id']
        self.submit(title='second')
        self.decide(a1, 'confirm', reason='ok')
        rows = self.c().get(f'{URL}?status=pending_ra')
        data = rows.data['results'] if isinstance(rows.data, dict) else rows.data
        self.assertEqual([r['title'] for r in data], ['second'])
