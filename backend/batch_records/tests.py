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
        r = self.client.post('/api/v1/batch-records/bpr/', {
            'mbr': str(self.mbr.pk), 'batch_number': 'B2', 'manufacture_date': '2026-01-02', 'status': 'released'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(BatchProductionRecord.objects.get(batch_number='B2').status, 'issued')

    def test_transition_endpoint_still_works_and_needs_real_password(self):
        url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/transition/'
        self.assertEqual(self.client.post(url, {'action': 'approved'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'action': 'approved', 'esig_password': 'wrong'}, format='json').status_code, 400)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'draft')
        r = self.client.post(url, {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'approved')
        self.assertEqual(r.data['status'], 'approved')

    def test_invalid_transition_rejected(self):
        url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/transition/'
        r = self.client.post(url, {'action': 'obsolete', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 400)
