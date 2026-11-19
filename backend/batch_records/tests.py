from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import Site
from batch_records.models import (
    BatchProductionRecord, BatchRelease, BPRStep, MasterBatchRecord, MBRStep,
)
from shared.models import ESignature

User = get_user_model()


def jwt_client(user):
    """Client that authenticates with a real JWT bearer token (the production path), not force_authenticate."""
    c = APIClient(raise_request_exception=False)
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(user)}')
    return c


class MBRSiteUniquenessTests(TestCase):
    """Golden rule 6: product+version is unique per site; site-less MBRs stay globally unique."""

    def setUp(self):
        self.site_a = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.site_b = Site.objects.create(name='Pune Plant', code='PUN')
        self.user = User.objects.create_user(username='u', password='Secret123!', role='QA')

    def make(self, site, product='P', version='1.0'):
        return MasterBatchRecord.objects.create(
            product=product, version=version, site=site, created_by=self.user, modified_by=self.user)

    def test_same_product_version_allowed_at_different_sites(self):
        self.make(self.site_a)
        self.make(self.site_b)
        self.assertEqual(MasterBatchRecord.objects.count(), 2)

    def test_duplicate_within_a_site_rejected(self):
        self.make(self.site_a)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(self.site_a)

    def test_duplicate_without_site_rejected(self):
        # NULLs are distinct in PostgreSQL unique indexes, so a conditional constraint must cover site=NULL.
        self.make(None)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make(None)

    def test_api_create_sets_site_and_rejects_duplicate_with_400(self):
        self.user.site = self.site_a
        self.user.save()
        c = jwt_client(self.user)
        body = {'product': 'Metformin', 'version': '1.0', 'site': self.site_b.pk}
        r = c.post('/api/v1/batch-records/mbr/', body, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(MasterBatchRecord.objects.get(pk=r.data['id']).site, self.site_a)  # client 'site' ignored
        self.assertEqual(c.post('/api/v1/batch-records/mbr/', body, format='json').status_code, 400)

    def test_api_create_allows_same_product_version_at_other_site(self):
        self.make(self.site_b, product='Metformin')
        self.user.site = self.site_a
        self.user.save()
        r = jwt_client(self.user).post('/api/v1/batch-records/mbr/', {'product': 'Metformin', 'version': '1.0'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)


class HistoryAttributionTests(TestCase):
    """Golden rule 2: history must say WHO changed a record, including for JWT-authenticated API calls."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(username='author', password='Secret123!', role='QA', site=self.site)

    def test_api_create_and_update_record_history_user(self):
        c = jwt_client(self.user)
        r = c.post('/api/v1/batch-records/mbr/', {'product': 'Metformin', 'version': '1.0'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        r2 = c.patch(f'/api/v1/batch-records/mbr/{r.data["id"]}/', {'description': 'changed'}, format='json')
        self.assertEqual(r2.status_code, 200, r2.content)
        mbr = MasterBatchRecord.objects.get(pk=r.data['id'])
        users = list(mbr.history.order_by('history_date').values_list('history_user', flat=True))
        self.assertEqual(len(users), 2)
        self.assertEqual(users, [self.user.pk, self.user.pk])

    def test_invalid_token_is_anonymous_not_an_error(self):
        c = APIClient(raise_request_exception=False)
        c.credentials(HTTP_AUTHORIZATION='Bearer not-a-token')
        self.assertEqual(c.get('/api/v1/batch-records/mbr/').status_code, 401)

    def test_user_does_not_leak_between_requests(self):
        c = jwt_client(self.user)
        c.get('/api/v1/batch-records/mbr/')
        mbr = MasterBatchRecord.objects.create(product='X', version='1', created_by=self.user)
        self.assertIsNone(mbr.history.first().history_user)  # outside a request: no stale user

    def test_new_history_models_exist_and_record_changes(self):
        mbr = MasterBatchRecord.objects.create(product='P', version='1', created_by=self.user, site=self.site)
        step = MBRStep.objects.create(mbr=mbr, step_number=1, description='d')
        step.description = 'd2'
        step.save()
        self.assertEqual(step.history.count(), 2)

        bpr = BatchProductionRecord.objects.create(
            mbr=mbr, batch_number='B1', manufacture_date='2026-01-01', created_by=self.user, site=self.site)
        bstep = BPRStep.objects.create(bpr=bpr, mbr_step=step, completed_by=self.user, actual_value='5')
        self.assertEqual(bstep.history.count(), 1)

        sig = ESignature.objects.create(
            user=self.user, password_hash='x', record_type='batchproductionrecord', record_id=str(bpr.pk), action='released')
        rel = BatchRelease.objects.create(
            bpr=bpr, released_by=self.user, esignature=sig, created_by=self.user, site=self.site)
        self.assertEqual(rel.history.count(), 1)


class StatusOnlyViaTransitionTests(TestCase):
    """Golden rule 3: the browser can never write status; transition() is the only route."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(username='qa', password='Secret123!', role='QA', site=self.site)
        self.client = jwt_client(self.user)
        self.mbr = MasterBatchRecord.objects.create(
            product='P', version='1', site=self.site, created_by=self.user, modified_by=self.user)
        self.bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.user)

    def test_mbr_create_cannot_set_status(self):
        r = self.client.post('/api/v1/batch-records/mbr/',
                             {'product': 'Q', 'version': '1', 'status': 'approved'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(MasterBatchRecord.objects.get(pk=r.data['id']).status, 'draft')

    def test_mbr_patch_and_put_cannot_change_status(self):
        url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/'
        self.assertEqual(self.client.patch(url, {'status': 'approved'}, format='json').status_code, 200)
        self.assertEqual(self.client.put(url, {'product': 'P', 'version': '1', 'status': 'obsolete'}, format='json').status_code, 200)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'draft')

    def test_bpr_patch_cannot_change_status(self):
        url = f'/api/v1/batch-records/bpr/{self.bpr.pk}/'
        r = self.client.patch(url, {'status': 'released'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.bpr.refresh_from_db()
        self.assertEqual(self.bpr.status, 'issued')

    def test_bpr_create_cannot_set_status(self):
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        r = self.client.post('/api/v1/batch-records/bpr/', {
            'mbr': str(self.mbr.pk), 'batch_number': 'B2', 'manufacture_date': '2026-01-02', 'status': 'released'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(BatchProductionRecord.objects.get(batch_number='B2').status, 'issued')

    def test_transition_endpoint_still_works_and_needs_real_password(self):
        approver = User.objects.create_user(username='qa2', password='Secret123!', role='QA Manager', site=self.site)
        client = jwt_client(approver)  # not the author: author != approver (approvals #1)
        url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/transition/'
        self.assertEqual(client.post(url, {'action': 'approved'}, format='json').status_code, 400)
        self.assertEqual(client.post(url, {'action': 'approved', 'esig_password': 'wrong'}, format='json').status_code, 400)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'draft')
        r = client.post(url, {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'approved')
        self.assertEqual(r.data['status'], 'approved')

    def test_invalid_transition_rejected(self):
        approver = User.objects.create_user(username='qa3', password='Secret123!', role='QA Manager', site=self.site)
        url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/transition/'
        r = jwt_client(approver).post(url, {'action': 'obsolete', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 400)


class BPRSiteTests(TestCase):
    """Golden rule 6 for batch production records."""

    def setUp(self):
        self.site_a = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.site_b = Site.objects.create(name='Pune Plant', code='PUN')
        self.user_a = User.objects.create_user(username='a', password='Secret123!', role='QA', site=self.site_a)
        self.user_b = User.objects.create_user(username='b', password='Secret123!', role='QA', site=self.site_b)
        self.mbr_a = MasterBatchRecord.objects.create(
            product='P', version='1', site=self.site_a, created_by=self.user_a, status='approved')
        self.mbr_b = MasterBatchRecord.objects.create(
            product='P', version='1', site=self.site_b, created_by=self.user_b, status='approved')

    def body(self, mbr, **extra):
        return dict({'mbr': str(mbr.pk), 'batch_number': 'B1', 'manufacture_date': '2026-01-01'}, **extra)

    def test_create_sets_site_and_user_and_is_visible_to_creator(self):
        c = jwt_client(self.user_a)
        r = c.post('/api/v1/batch-records/bpr/', self.body(self.mbr_a, site=self.site_b.pk), format='json')
        self.assertEqual(r.status_code, 201, r.content)
        bpr = BatchProductionRecord.objects.get(pk=r.data['id'])
        self.assertEqual(bpr.site, self.site_a)
        self.assertEqual(bpr.created_by, self.user_a)
        self.assertEqual(c.get(f'/api/v1/batch-records/bpr/{bpr.pk}/').status_code, 200)
        self.assertEqual(jwt_client(self.user_b).get(f'/api/v1/batch-records/bpr/{bpr.pk}/').status_code, 404)

    def test_cannot_link_to_another_sites_mbr(self):
        r = jwt_client(self.user_a).post('/api/v1/batch-records/bpr/', self.body(self.mbr_b), format='json')
        self.assertEqual(r.status_code, 400, r.content)
        self.assertFalse(BatchProductionRecord.objects.exists())

    def test_unknown_mbr_gives_same_answer_as_other_sites_mbr(self):
        import uuid
        c = jwt_client(self.user_a)
        other = c.post('/api/v1/batch-records/bpr/', self.body(self.mbr_b), format='json')
        missing = c.post('/api/v1/batch-records/bpr/', dict(self.body(self.mbr_a), mbr=str(uuid.uuid4())), format='json')
        self.assertEqual(other.status_code, 400)
        self.assertEqual(missing.status_code, 400)


class SoftDeleteTests(TestCase):
    """Golden rule 1: DELETE never hard-deletes (and never returns 500)."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(username='qa', password='Secret123!', role='QA', site=self.site)
        self.client = jwt_client(self.user)
        self.mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.user)

    def url(self):
        return f'/api/v1/batch-records/mbr/{self.mbr.pk}/'

    def test_delete_draft_mbr_soft_deletes_with_history_user(self):
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        self.mbr.refresh_from_db()  # the row still exists
        self.assertFalse(self.mbr.is_active)
        self.assertEqual(self.mbr.modified_by, self.user)
        self.assertEqual(self.mbr.history.first().history_user, self.user)
        self.assertEqual(self.client.get(self.url()).status_code, 404)  # hidden from the API

    def test_delete_non_draft_mbr_refused(self):
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        self.assertEqual(self.client.delete(self.url()).status_code, 409)
        self.mbr.refresh_from_db()
        self.assertTrue(self.mbr.is_active)

    def test_delete_mbr_with_batch_records_refused(self):
        BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.user)
        self.assertEqual(self.client.delete(self.url()).status_code, 409)
        self.mbr.refresh_from_db()
        self.assertTrue(self.mbr.is_active)

    def test_delete_other_sites_mbr_is_404(self):
        other_site = Site.objects.create(name='Pune Plant', code='PUN')
        other = User.objects.create_user(username='o', password='Secret123!', role='QA', site=other_site)
        self.assertEqual(jwt_client(other).delete(self.url()).status_code, 404)
        self.mbr.refresh_from_db()
        self.assertTrue(self.mbr.is_active)

    def test_bpr_delete_only_when_issued(self):
        bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.user)
        url = f'/api/v1/batch-records/bpr/{bpr.pk}/'
        BatchProductionRecord.objects.filter(pk=bpr.pk).update(status='in_progress')
        self.assertEqual(self.client.delete(url).status_code, 409)
        BatchProductionRecord.objects.filter(pk=bpr.pk).update(status='issued')
        self.assertEqual(self.client.delete(url).status_code, 204)
        bpr.refresh_from_db()
        self.assertFalse(bpr.is_active)

    def test_model_level_hard_delete_still_blocked(self):
        with self.assertRaises(NotImplementedError):
            self.mbr.delete()


class BPRStepDeviationHistoryTests(TestCase):
    """Golden rule 2: the deviation link written by BPRStep.save() must appear in history."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(username='op', password='Secret123!', role='Production', site=self.site)
        self.mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.user)
        self.mbr_step = MBRStep.objects.create(mbr=self.mbr, step_number=1, description='d', expected_range='95.0-105.0')
        self.bpr = BatchProductionRecord.objects.create(
            mbr=self.mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.user)

    def _deviation(self):
        from quality.models import Deviation
        return Deviation.objects.create(
            title='t', description='d', risk_level='MAJOR', department='P', raised_by=self.user, occurrence_date='2026-01-01')

    def test_deviation_link_is_recorded_in_history(self):
        from unittest import mock
        dev = self._deviation()
        step = BPRStep(bpr=self.bpr, mbr_step=self.mbr_step, completed_by=self.user, actual_value='120')
        step._history_user = self.user
        with mock.patch('quality.models.Deviation.objects.create', return_value=dev):
            step.save()
        step.refresh_from_db()
        self.assertEqual(step.deviation_linked, dev)
        rows = list(step.history.order_by('history_id'))
        self.assertEqual([r.history_type for r in rows], ['+', '~'])
        self.assertIsNone(rows[0].deviation_linked_id)
        self.assertEqual(rows[1].deviation_linked_id, dev.pk)
        self.assertEqual([r.history_user for r in rows], [self.user, self.user])

    def test_in_range_value_creates_no_link_and_one_history_row(self):
        step = BPRStep.objects.create(bpr=self.bpr, mbr_step=self.mbr_step, completed_by=self.user, actual_value='100')
        self.assertIsNone(step.deviation_linked)
        self.assertEqual(step.history.count(), 1)


class BPRSourceMBRTests(TestCase):
    """Approvals #6: a BPR can only start from an approved MBR, and keeps that exact MBR version."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(username='op', password='Secret123!', role='Production', site=self.site)
        self.client = jwt_client(self.user)

    def mbr(self, version, status):
        return MasterBatchRecord.objects.create(product='P', version=version, site=self.site, created_by=self.user, status=status)

    def create(self, mbr, number='B1'):
        return self.client.post('/api/v1/batch-records/bpr/', {
            'mbr': str(mbr.pk), 'batch_number': number, 'manufacture_date': '2026-01-01'}, format='json')

    def test_approved_mbr_allowed(self):
        self.assertEqual(self.create(self.mbr('1', 'approved')).status_code, 201)

    def test_draft_and_obsolete_mbr_blocked(self):
        for i, status in enumerate(('draft', 'obsolete')):
            r = self.create(self.mbr(str(i + 2), status), number=f'X{i}')
            self.assertEqual(r.status_code, 400, (status, r.content))
            self.assertIn('approved', str(r.data['mbr']))
        self.assertFalse(BatchProductionRecord.objects.exists())

    def test_source_mbr_cannot_be_changed_later(self):
        first, second = self.mbr('1', 'approved'), self.mbr('2', 'approved')
        bpr_id = self.create(first).data['id']
        url = f'/api/v1/batch-records/bpr/{bpr_id}/'
        r = self.client.patch(url, {'mbr': str(second.pk)}, format='json')
        self.assertEqual(r.status_code, 400, r.content)
        self.assertEqual(str(BatchProductionRecord.objects.get(pk=bpr_id).mbr_id), str(first.pk))
        # sending the same MBR is harmless
        self.assertEqual(self.client.patch(url, {'mbr': str(first.pk), 'actual_yield': '5'}, format='json').status_code, 200)


class RolePermissionTests(TestCase):
    """Approvals #1: Production + QA author; QA alone approves; author cannot approve; Viewer read-only."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.users = {role: User.objects.create_user(username=role.replace(' ', '_'), password='Secret123!', role=role, site=self.site)
                      for role in ('Production', 'QA', 'QA Executive', 'QA Manager', 'QA Head', 'Viewer', 'QC', 'Warehouse', 'Admin')}
        self.body = {'product': 'Metformin', 'version': '1.0'}

    def c(self, role):
        return jwt_client(self.users[role])

    def test_production_and_qa_can_create_drafts(self):
        for i, role in enumerate(('Production', 'QA', 'QA Executive', 'QA Manager', 'QA Head')):
            r = self.c(role).post('/api/v1/batch-records/mbr/', dict(self.body, version=str(i)), format='json')
            self.assertEqual(r.status_code, 201, (role, r.content))

    def test_other_roles_cannot_create_but_can_read(self):
        for role in ('Viewer', 'QC', 'Warehouse', 'Admin'):
            self.assertEqual(self.c(role).post('/api/v1/batch-records/mbr/', self.body, format='json').status_code, 403, role)
            self.assertEqual(self.c(role).get('/api/v1/batch-records/mbr/').status_code, 200, role)
        self.assertFalse(MasterBatchRecord.objects.exists())

    def test_viewer_cannot_edit_or_delete(self):
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.users['QA'])
        url = f'/api/v1/batch-records/mbr/{mbr.pk}/'
        self.assertEqual(self.c('Viewer').patch(url, {'description': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.c('Viewer').delete(url).status_code, 403)
        self.assertEqual(self.c('Production').patch(url, {'description': 'x'}, format='json').status_code, 200)

    def approve(self, role, mbr, password='Secret123!'):
        return self.c(role).post(f'/api/v1/batch-records/mbr/{mbr.pk}/transition/',
                                 {'action': 'approved', 'esig_password': password}, format='json')

    def test_only_qa_roles_approve(self):
        for i, role in enumerate(('Production', 'Viewer', 'QC', 'Warehouse', 'Admin')):
            mbr = MasterBatchRecord.objects.create(product='P', version=f'p{i}', site=self.site, created_by=self.users['Production'])
            self.assertEqual(self.approve(role, mbr).status_code, 403, role)
            mbr.refresh_from_db()
            self.assertEqual(mbr.status, 'draft')
        for i, role in enumerate(('QA', 'QA Executive', 'QA Manager', 'QA Head')):
            mbr = MasterBatchRecord.objects.create(product='P', version=f'q{i}', site=self.site, created_by=self.users['Production'])
            self.assertEqual(self.approve(role, mbr).status_code, 200, role)
            mbr.refresh_from_db()
            self.assertEqual(mbr.status, 'approved')

    def test_author_cannot_approve_own_mbr(self):
        r = self.c('QA').post('/api/v1/batch-records/mbr/', self.body, format='json')
        mbr = MasterBatchRecord.objects.get(pk=r.data['id'])
        denied = self.approve('QA', mbr)
        self.assertEqual(denied.status_code, 403)
        self.assertIn('cannot approve', denied.data['error'])
        mbr.refresh_from_db()
        self.assertEqual(mbr.status, 'draft')
        self.assertEqual(self.approve('QA Head', mbr).status_code, 200)

    def test_someone_who_edited_the_mbr_cannot_approve_it(self):
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.users['Production'])
        self.assertEqual(self.c('QA Manager').patch(
            f'/api/v1/batch-records/mbr/{mbr.pk}/', {'description': 'tweak'}, format='json').status_code, 200)
        self.assertEqual(self.approve('QA Manager', mbr).status_code, 403)  # editor is an author too
        self.assertEqual(self.approve('QA Head', mbr).status_code, 200)

    def test_approval_creates_signature_record(self):
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.users['Production'])
        self.assertEqual(self.approve('QA', mbr, password='wrong').status_code, 400)
        self.assertEqual(ESignature.objects.count(), 0)
        self.assertEqual(self.approve('QA', mbr).status_code, 200)
        self.assertEqual(ESignature.objects.get().user, self.users['QA'])

    def test_other_site_users_cannot_see_or_approve(self):
        other_site = Site.objects.create(name='Pune Plant', code='PUN')
        outsider = User.objects.create_user(username='out', password='Secret123!', role='QA Head', site=other_site)
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.users['Production'])
        r = jwt_client(outsider).post(f'/api/v1/batch-records/mbr/{mbr.pk}/transition/',
                                      {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 404)

    def test_only_qa_releases_batch_records(self):
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.users['QA'], status='approved')
        bpr = BatchProductionRecord.objects.create(
            mbr=mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.users['Production'],
            status='completed')
        url = f'/api/v1/batch-records/bpr/{bpr.pk}/transition/'
        body = {'action': 'released', 'esig_password': 'Secret123!'}
        self.assertEqual(self.c('Production').post(url, body, format='json').status_code, 403)
        self.assertEqual(self.c('QA').post(url, body, format='json').status_code, 200)
