from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Site
from batch_records.models import BatchProductionRecord, MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client
from core.models import AuditLog
from quality.models import ChangeControl
from shared.models import ESignature

User = get_user_model()
BASE = '/api/v1/batch-records/mbr/'


class ControlledRevisionTests(TestCase):
    """Approvals #5: changes to an approved MBR go through a controlled revision."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.prod = User.objects.create_user(username='prod', password='Secret123!', role='Production', site=self.site)
        self.qa1 = User.objects.create_user(username='qa1', password='Secret123!', role='QA Manager', site=self.site)
        self.qa2 = User.objects.create_user(username='qa2', password='Secret123!', role='QA Head', site=self.site)
        self.v1 = MasterBatchRecord.objects.create(
            product='Metformin', version='1', site=self.site, created_by=self.prod, status='effective',
            theoretical_yield='200', yield_formula='a/t*100', description='first')
        # steps are added while still a draft would be normal; here insert directly before locking via update
        MasterBatchRecord.objects.filter(pk=self.v1.pk).update(status='draft')
        self.v1.refresh_from_db()
        MBRStep.objects.create(mbr=self.v1, step_number=1, description='Line clearance', is_critical=True, esig_required=True)
        MBRStep.objects.create(mbr=self.v1, step_number=2, description='Compression', expected_range='95-105')
        MasterBatchRecord.objects.filter(pk=self.v1.pk).update(status='effective')
        self.v1.refresh_from_db()
        self.cc = ChangeControl.objects.create(
            title='Tighten limit', description='d', justification='j', department='Production', initiator=self.prod, status='DRAFT')
        self.body = {'new_version': '2', 'revision_reason': 'Compression limit tightened',
                     'impact_assessment': 'Affects compression step only; no registered-process impact assessed.',
                     'change_control': self.cc.pk}

    def revise(self, user=None, **over):
        return jwt_client(user or self.prod).post(f'{BASE}{self.v1.pk}/revise/', dict(self.body, **over), format='json')

    def approve(self, mbr, user):
        return jwt_client(user).post(f'{BASE}{mbr.pk}/transition/', {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')

    def make_effective(self, mbr, user=None):
        return jwt_client(user or self.qa2).post(
            f'{BASE}{mbr.pk}/transition/', {'action': 'effective', 'esig_password': 'Secret123!'}, format='json')

    def set_cc(self, status):
        ChangeControl.objects.filter(pk=self.cc.pk).update(status=status)

    # --- creating a revision ---
    def test_revise_creates_linked_draft_copy_and_leaves_original_untouched(self):
        r = self.revise()
        self.assertEqual(r.status_code, 201, r.content)
        new = MasterBatchRecord.objects.get(pk=r.data['id'])
        self.assertEqual((new.status, new.version, new.supersedes_id, new.site), ('draft', '2', self.v1.pk, self.site))
        self.assertEqual((new.created_by, new.change_control), (self.prod, self.cc))
        self.assertEqual(new.revision_reason, self.body['revision_reason'])
        self.assertEqual([(s.step_number, s.description, s.is_critical) for s in new.steps.all()],
                         [(1, 'Line clearance', True), (2, 'Compression', False)])
        self.v1.refresh_from_db()
        self.assertEqual((self.v1.status, self.v1.steps.count()), ('effective', 2))   # original unchanged
        self.assertEqual(r.data['change_control_ref'], self.cc.cc_id)

    def test_only_approved_or_effective_mbr_can_be_revised(self):
        MasterBatchRecord.objects.filter(pk=self.v1.pk).update(status='draft')
        self.assertEqual(self.revise().status_code, 409)
        MasterBatchRecord.objects.filter(pk=self.v1.pk).update(status='obsolete')
        self.assertEqual(self.revise().status_code, 409)

    def test_required_fields_and_validation(self):
        for field in ('new_version', 'revision_reason', 'impact_assessment', 'change_control'):
            body = {k: v for k, v in self.body.items() if k != field}
            r = jwt_client(self.prod).post(f'{BASE}{self.v1.pk}/revise/', body, format='json')
            self.assertEqual(r.status_code, 400, field)
            self.assertIn(field, r.data)
        self.assertEqual(self.revise(new_version='1').status_code, 400)             # same version
        self.assertEqual(self.revise(change_control=99999).status_code, 400)        # unknown change control
        self.assertEqual(self.revise(revision_reason='   ').status_code, 400)
        self.assertEqual(MasterBatchRecord.objects.count(), 1)

    def test_one_open_draft_revision_at_a_time(self):
        self.assertEqual(self.revise().status_code, 201)
        self.assertEqual(self.revise(new_version='3').status_code, 409)

    def test_new_version_must_not_already_exist_at_the_site(self):
        MasterBatchRecord.objects.create(product='Metformin', version='7', site=self.site, created_by=self.prod)
        self.assertEqual(self.revise(new_version='7').status_code, 400)

    def test_viewer_cannot_revise_and_other_site_cannot_see(self):
        viewer = User.objects.create_user(username='v', password='Secret123!', role='Viewer', site=self.site)
        self.assertEqual(self.revise(viewer).status_code, 403)
        other_site = Site.objects.create(name='Pune Plant', code='PUN')
        outsider = User.objects.create_user(username='o', password='Secret123!', role='QA Head', site=other_site)
        self.assertEqual(self.revise(outsider).status_code, 404)

    def test_revision_details_only_allowed_on_a_revision(self):
        r = jwt_client(self.prod).post(BASE, {'product': 'X', 'version': '1', 'impact_assessment': 'nope'}, format='json')
        self.assertEqual(r.status_code, 400)
        new_id = self.revise().data['id']
        ok = jwt_client(self.prod).patch(f'{BASE}{new_id}/', {'impact_assessment': 'updated assessment'}, format='json')
        self.assertEqual(ok.status_code, 200, ok.content)

    # --- approving a revision ---
    def test_revision_needs_approved_change_control(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        for status in ('DRAFT', 'EVALUATION', 'APPROVAL'):
            self.set_cc(status)
            r = self.approve(new, self.qa1)
            self.assertEqual(r.status_code, 409, status)
            self.assertIn(self.cc.cc_id, r.data['error'])
        new.refresh_from_db()
        self.assertEqual(new.status, 'draft')
        self.set_cc('IMPLEMENTATION')
        self.assertEqual(self.approve(new, self.qa1).status_code, 200)

    def test_revision_needs_reason_and_assessment_at_approval(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        MasterBatchRecord.objects.filter(pk=new.pk).update(impact_assessment='')
        self.set_cc('CLOSED')
        r = self.approve(new, self.qa1)
        self.assertEqual(r.status_code, 409)
        self.assertIn('impact assessment', r.data['error'])

    def test_revision_is_approved_then_made_effective_and_only_then_replaces_the_old_version(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('IMPLEMENTATION')
        self.assertEqual(self.approve(new, self.qa1).status_code, 200)
        new.refresh_from_db()
        self.v1.refresh_from_db()
        self.assertEqual((new.status, self.v1.status), ('approved', 'effective'))     # approval alone replaces nothing
        r = self.make_effective(new)
        self.assertEqual(r.status_code, 200, r.content)
        new.refresh_from_db()
        self.v1.refresh_from_db()
        self.assertEqual((new.status, self.v1.status), ('effective', 'superseded'))
        self.assertIsNotNone(new.effective_at)
        # two signatures, one per stage, by different people; audit entries for both versions
        sigs = list(ESignature.objects.filter(record_id=str(new.pk)).order_by('signed_at'))
        self.assertEqual([(s.action, s.user) for s in sigs], [('approved', self.qa1), ('effective', self.qa2)])
        old_log = AuditLog.objects.get(object_id=str(self.v1.pk))
        self.assertEqual(old_log.changes['status'], {'old': 'effective', 'new': 'superseded'})

    def test_old_batches_keep_their_version_and_new_batches_use_the_new_one(self):
        bpr = BatchProductionRecord.objects.create(
            mbr=self.v1, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.prod, status='in_progress')
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('IMPLEMENTATION')
        self.approve(new, self.qa1)
        self.assertEqual(self.make_effective(new).status_code, 200)
        self.v1.refresh_from_db()
        self.assertEqual(self.v1.status, 'superseded')
        bpr.refresh_from_db()
        self.assertEqual((bpr.mbr_id, bpr.status), (self.v1.pk, 'in_progress'))          # the running batch is untouched
        # ... and can carry on to completion on its original, now superseded, version
        step = self.v1.steps.get(step_number=2)
        r = jwt_client(self.prod).patch(f'/api/v1/batch-records/bpr/{bpr.pk}/steps/{step.pk}/', {'actual_value': 'ok'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        done = jwt_client(self.qa1).post(f'/api/v1/batch-records/bpr/{bpr.pk}/transition/', {'action': 'completed'}, format='json')
        self.assertEqual(done.status_code, 200, done.content)
        bpr.refresh_from_db()
        self.assertEqual((bpr.mbr_id, bpr.status), (self.v1.pk, 'completed'))
        # new batches: only from the currently effective version
        body = {'batch_number': 'B2', 'manufacture_date': '2026-02-01'}
        bpr_url = '/api/v1/batch-records/bpr/'
        self.assertEqual(jwt_client(self.prod).post(bpr_url, dict(body, mbr=str(self.v1.pk)), format='json').status_code, 400)
        self.assertEqual(jwt_client(self.prod).post(bpr_url, dict(body, mbr=str(new.pk)), format='json').status_code, 201)

    def test_only_the_qa_head_makes_a_version_effective_and_not_an_author(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('IMPLEMENTATION')
        self.approve(new, self.qa1)
        for user in (self.prod, self.qa1):
            self.assertEqual(self.make_effective(new, user).status_code, 403, user.role)
        new.refresh_from_db()
        self.assertEqual(new.status, 'approved')
        author_head = User.objects.create_user(username='head_author', password='Secret123!', role='QA Head', site=self.site)
        mine = MasterBatchRecord.objects.get(pk=jwt_client(author_head).post(
            f'{BASE}{self.v1.pk}/revise/', dict(self.body, new_version='9'), format='json').data['id'])
        self.approve(mine, self.qa1)
        self.assertEqual(self.make_effective(mine, author_head).status_code, 403)       # the QA Head authored it

    def test_effective_needs_a_valid_signature_and_leaves_both_versions_alone(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('IMPLEMENTATION')
        self.approve(new, self.qa1)
        r = jwt_client(self.qa2).post(f'{BASE}{new.pk}/transition/', {'action': 'effective', 'esig_password': 'wrong'}, format='json')
        self.assertEqual(r.status_code, 400)
        new.refresh_from_db()
        self.v1.refresh_from_db()
        self.assertEqual((new.status, self.v1.status, new.effective_at), ('approved', 'effective', None))

    def test_superseded_cannot_be_set_by_hand_and_effective_needs_approval_first(self):
        r = jwt_client(self.qa2).post(f'{BASE}{self.v1.pk}/transition/', {'action': 'superseded'}, format='json')
        self.assertEqual(r.status_code, 400)
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('IMPLEMENTATION')
        self.assertEqual(self.make_effective(new).status_code, 400)                    # draft -> effective is not a transition

    def test_a_second_effective_version_must_be_a_revision_of_the_first(self):
        other = MasterBatchRecord.objects.create(product='Metformin', version='5', site=self.site, created_by=self.prod)
        MasterBatchRecord.objects.filter(pk=other.pk).update(status='approved')
        r = self.make_effective(other)
        self.assertEqual(r.status_code, 409, r.content)
        self.assertIn('already effective', r.data['error'])
        other.refresh_from_db()
        self.assertEqual(other.status, 'approved')

    def test_variants_can_be_effective_side_by_side(self):
        sibling = MasterBatchRecord.objects.create(product='Metformin', version='1', variant='850 mg', site=self.site, created_by=self.prod)
        MasterBatchRecord.objects.filter(pk=sibling.pk).update(status='approved')
        self.assertEqual(self.make_effective(sibling).status_code, 200)

    def test_failed_signature_leaves_both_versions_unchanged(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('CLOSED')
        r = jwt_client(self.qa1).post(f'{BASE}{new.pk}/transition/', {'action': 'approved', 'esig_password': 'wrong'}, format='json')
        self.assertEqual(r.status_code, 400)
        new.refresh_from_db()
        self.v1.refresh_from_db()
        self.assertEqual((new.status, self.v1.status), ('draft', 'effective'))
        self.assertEqual(ESignature.objects.count(), 0)

    def test_reviser_cannot_approve_own_revision(self):
        new = MasterBatchRecord.objects.get(pk=self.revise(self.qa1).data['id'])   # QA Manager authors it
        self.set_cc('CLOSED')
        self.assertEqual(self.approve(new, self.qa1).status_code, 403)
        self.assertEqual(self.approve(new, self.qa2).status_code, 200)

    def test_approved_revision_is_itself_locked(self):
        new = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('CLOSED')
        self.approve(new, self.qa1)
        r = jwt_client(self.prod).patch(f'{BASE}{new.pk}/', {'revision_reason': 'rewrite history'}, format='json')
        self.assertEqual(r.status_code, 409)

    # --- retrieving old versions ---
    def test_revision_history_lists_all_versions_with_batches(self):
        bpr = BatchProductionRecord.objects.create(
            mbr=self.v1, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.prod)
        v2 = MasterBatchRecord.objects.get(pk=self.revise().data['id'])
        self.set_cc('CLOSED')
        self.approve(v2, self.qa1)
        self.make_effective(v2)
        v3 = MasterBatchRecord.objects.get(pk=jwt_client(self.prod).post(
            f'{BASE}{v2.pk}/revise/', dict(self.body, new_version='3'), format='json').data['id'])
        for start in (self.v1, v2, v3):                      # same chain whichever version you ask from
            r = jwt_client(self.prod).get(f'{BASE}{start.pk}/revisions/')
            self.assertEqual(r.status_code, 200, r.content)
            self.assertEqual([v['version'] for v in r.data['versions']], ['1', '2', '3'])
            self.assertEqual([v['status'] for v in r.data['versions']], ['superseded', 'effective', 'draft'])
        first = r.data['versions'][0]
        self.assertEqual(first['batch_records'], [{'id': str(bpr.pk), 'batch_number': 'B1', 'status': 'issued'}])
        self.assertEqual(r.data['versions'][1]['revision_reason'], self.body['revision_reason'])
        self.assertEqual(r.data['versions'][1]['change_control'], self.cc.cc_id)
        # a superseded version stays retrievable on its own
        self.assertEqual(jwt_client(self.prod).get(f'{BASE}{self.v1.pk}/').status_code, 200)

    def test_history_is_site_scoped(self):
        other_site = Site.objects.create(name='Pune Plant', code='PUN')
        outsider = User.objects.create_user(username='o', password='Secret123!', role='QA Head', site=other_site)
        self.assertEqual(jwt_client(outsider).get(f'{BASE}{self.v1.pk}/revisions/').status_code, 404)
