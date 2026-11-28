from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Site
from batch_records.models import BatchProductionRecord, ExcursionRiskCriterion, MasterBatchRecord
from batch_records.tests import jwt_client
from docstudio.models import RegulatoryAssessment

User = get_user_model()


class UserWithoutSiteTests(TestCase):
    """Golden rule 6: records always belong to the creator's site; a user with no site cannot create them."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        mk = lambda n, r, site=None: User.objects.create_user(username=n, password='Secret123!', role=r, site=site)  # noqa: E731
        self.prod_nosite, self.head_nosite, self.ra_nosite = mk('p0', 'Production'), mk('h0', 'QA Head'), mk('r0', 'Regulatory Affairs')
        self.prod = mk('p1', 'Production', self.site)
        self.mbr = MasterBatchRecord.objects.create(
            product='P', version='1', site=self.site, created_by=self.prod, status='effective')

    def assert_refused(self, response):
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('site', response.data)
        self.assertIn('no site', str(response.data['site']))

    def test_mbr_create_refused_without_a_site(self):
        self.assert_refused(jwt_client(self.prod_nosite).post('/api/v1/batch-records/mbr/', {'product': 'X', 'version': '1'}, format='json'))
        self.assertEqual(MasterBatchRecord.objects.count(), 1)

    def test_bpr_create_refused_without_a_site(self):
        r = jwt_client(self.prod_nosite).post('/api/v1/batch-records/bpr/', {
            'mbr': str(self.mbr.pk), 'batch_number': 'B1', 'manufacture_date': '2026-01-01'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(BatchProductionRecord.objects.exists())

    def test_risk_criterion_create_refused_without_a_site(self):
        self.assert_refused(jwt_client(self.head_nosite).post('/api/v1/batch-records/risk-criteria/', {'question': 'q?'}, format='json'))
        self.assertFalse(ExcursionRiskCriterion.objects.exists())

    def test_regulatory_assessment_refused_without_a_site(self):
        r = jwt_client(self.ra_nosite).post('/api/v1/docstudio/regulatory-assessments/', {
            'title': 't', 'facts': {'site_change': True}}, format='json')
        self.assert_refused(r)
        self.assertFalse(RegulatoryAssessment.objects.exists())

    def test_users_with_a_site_still_create_in_their_own_site(self):
        r = jwt_client(self.prod).post('/api/v1/batch-records/mbr/', {'product': 'X', 'version': '1'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(MasterBatchRecord.objects.get(pk=r.data['id']).site, self.site)

    def test_reading_is_not_affected(self):
        self.assertEqual(jwt_client(self.prod_nosite).get('/api/v1/batch-records/mbr/').status_code, 200)
