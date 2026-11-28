from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Site
from batch_records.models import MasterBatchRecord
from docstudio.stage_library import LIBRARY_STATUS

User = get_user_model()


class DocStudioPermissionAndGateTests(TestCase):
    """Approvals #1 (who may create) and #3 (no regulated use of an unreviewed template)."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.author = User.objects.create_user(username='prod', password='Secret123!', role='Production', site=self.site)
        self.qa = User.objects.create_user(username='qa', password='Secret123!', role='QA Manager', site=self.site)
        self.viewer = User.objects.create_user(username='view', password='Secret123!', role='Viewer', site=self.site)
        self.payload = {'product': 'Metformin 500 mg', 'dosage_form': 'api_synthesis', 'version': '1.0', 'batch_size': '200 kg',
                        'theoretical_yield': 200, 'yield_formula': 'actual/theoretical*100'}

    def api(self, user):
        c = APIClient(raise_request_exception=False)
        c.force_authenticate(user)
        return c

    def create(self, user=None):
        return self.api(user or self.author).post('/api/v1/docstudio/mbr/create/', self.payload, format='json')

    def test_viewer_cannot_create_but_can_preview(self):
        self.assertEqual(self.create(self.viewer).status_code, 403)
        r = self.api(self.viewer).post('/api/v1/docstudio/mbr/skeleton/', self.payload, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(MasterBatchRecord.objects.exists())

    def test_production_can_create_and_records_template_provenance(self):
        r = self.create()
        self.assertEqual(r.status_code, 201, r.data)
        mbr = MasterBatchRecord.objects.get(pk=r.data['id'])
        self.assertEqual((mbr.source_template, mbr.source_template_version), ('api_synthesis', LIBRARY_STATUS['version']))

    def approve(self, mbr):
        return self.api(self.qa).post(f'/api/v1/batch-records/mbr/{mbr.pk}/transition/',
                                      {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')

    def test_unreviewed_template_blocks_approval(self):
        mbr = MasterBatchRecord.objects.get(pk=self.create().data['id'])
        r = self.approve(mbr)
        self.assertEqual(r.status_code, 409, r.data)
        self.assertIn('NexGen', r.data['error'])
        mbr.refresh_from_db()
        self.assertEqual(mbr.status, 'draft')

    def test_reviewed_template_version_allows_approval(self):
        mbr = MasterBatchRecord.objects.get(pk=self.create().data['id'])
        with mock.patch.dict(LIBRARY_STATUS, {'expert_reviewed': True}):
            self.assertEqual(self.approve(mbr).status_code, 200)

    def test_mbr_built_from_an_older_template_version_stays_blocked(self):
        mbr = MasterBatchRecord.objects.get(pk=self.create().data['id'])
        with mock.patch.dict(LIBRARY_STATUS, {'expert_reviewed': True, 'version': '0.2'}):
            self.assertEqual(self.approve(mbr).status_code, 409)  # created from 0.1, only 0.2 is reviewed

    def test_mbr_not_from_a_template_is_not_gated(self):
        mbr = MasterBatchRecord.objects.create(product='Manual', version='1', site=self.site, created_by=self.author)
        self.assertEqual(self.approve(mbr).status_code, 200)
