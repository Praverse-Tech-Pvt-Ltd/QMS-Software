from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Site
from accounts.permissions import MBR_APPROVER_ROLES, MBR_AUTHOR_ROLES, QA_ROLES, REGULATORY_ROLES, RISK_CRITERIA_ROLES, is_regulatory
from batch_records.models import BatchProductionRecord, Excursion, MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client

User = get_user_model()
RA = 'Regulatory Affairs'


class RegulatoryAffairsRoleTests(TestCase):
    """The Regulatory Affairs role exists in the existing RBAC and carries no batch-record powers by itself."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.ra = User.objects.create_user(username='ra', password='Secret123!', role=RA, site=self.site)
        self.op = User.objects.create_user(username='op', password='Secret123!', role='Production', site=self.site)
        self.qa = User.objects.create_user(username='qa', password='Secret123!', role='QA Manager', site=self.site)

    # --- the role itself ---
    def test_role_is_a_valid_choice_with_a_label(self):
        self.assertEqual(User.Role.REGULATORY_AFFAIRS.value, RA)
        self.assertIn((RA, 'Regulatory Affairs'), User.Role.choices)
        self.ra.full_clean(exclude=['employee_id'])               # passes model validation
        bogus = User(username='x', role='Regulatory Affair')
        with self.assertRaises(ValidationError):
            bogus.full_clean(exclude=['password', 'employee_id'])

    def test_existing_roles_are_unchanged(self):
        self.assertEqual(
            [v for v, _ in User.Role.choices],
            ['Admin', 'QA Head', 'QA Manager', 'QA Executive', 'QA', 'QC', 'Production', 'Warehouse', RA, 'Viewer'])
        self.assertEqual(User.objects.create_user(username='d', password='Secret123!').role, 'Viewer')   # default still Viewer

    def test_login_reports_the_role(self):
        r = APIClient().post('/api/auth/login/', {'username': 'ra', 'password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data['role'], RA)

    def test_cannot_self_assign_the_role_at_registration(self):
        r = APIClient().post('/api/auth/register/', {
            'username': 'sneaky', 'email': 's@example.com', 'password': 'Secret123!', 'role': RA}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(User.objects.get(username='sneaky').role, 'Viewer')

    # --- permission constants ---
    def test_helper_and_constants(self):
        self.assertTrue(is_regulatory(self.ra))
        self.assertFalse(is_regulatory(self.qa))
        self.assertEqual(REGULATORY_ROLES, (RA,))
        for roles in (MBR_AUTHOR_ROLES, MBR_APPROVER_ROLES, QA_ROLES, RISK_CRITERIA_ROLES):
            self.assertNotIn(RA, roles)

    # --- no batch-record powers: read like any signed-in user, write nothing ---
    def test_can_read_but_not_author_approve_or_assess(self):
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.op)
        step = MBRStep.objects.create(mbr=mbr, step_number=1, description='s', is_critical=True, esig_required=True,
                                      lower_limit='1', upper_limit='5')
        c = jwt_client(self.ra)
        base = '/api/v1/batch-records/'
        self.assertEqual(c.get(f'{base}mbr/').status_code, 200)
        self.assertEqual(c.get(f'{base}mbr/{mbr.pk}/').status_code, 200)
        self.assertEqual(c.get(f'{base}mbr/{mbr.pk}/steps/').status_code, 200)
        # authoring
        self.assertEqual(c.post(f'{base}mbr/', {'product': 'X', 'version': '1'}, format='json').status_code, 403)
        self.assertEqual(c.patch(f'{base}mbr/{mbr.pk}/', {'description': 'x'}, format='json').status_code, 403)
        self.assertEqual(c.post(f'{base}mbr/{mbr.pk}/steps/', {'description': 'x'}, format='json').status_code, 403)
        self.assertEqual(c.delete(f'{base}mbr/{mbr.pk}/').status_code, 403)
        self.assertEqual(c.post('/api/v1/docstudio/mbr/create/', {
            'product': 'P', 'dosage_form': 'oral_solid_tablet', 'version': '1'}, format='json').status_code, 403)
        # approving
        body = {'action': 'approved', 'esig_password': 'Secret123!'}
        self.assertEqual(c.post(f'{base}mbr/{mbr.pk}/transition/', body, format='json').status_code, 403)
        mbr.refresh_from_db()
        self.assertEqual(mbr.status, 'draft')
        # batch execution, excursions, corrections, criteria, release
        MasterBatchRecord.objects.filter(pk=mbr.pk).update(status='approved')
        bpr = BatchProductionRecord.objects.create(
            mbr=mbr, batch_number='B1', manufacture_date='2026-01-01', site=self.site, created_by=self.op, status='in_progress')
        self.assertEqual(c.patch(f'{base}bpr/{bpr.pk}/steps/{step.pk}/', {'actual_value': '3'}, format='json').status_code, 403)
        jwt_client(self.op).patch(f'{base}bpr/{bpr.pk}/steps/{step.pk}/', {'actual_value': '9', 'esig_password': 'Secret123!'}, format='json')
        exc = Excursion.objects.get()
        self.assertEqual(c.get(f'{base}excursions/{exc.pk}/').status_code, 200)                    # may read
        assess = {'rationale': 'x', 'deviation_required': False, 'esig_password': 'Secret123!'}
        self.assertEqual(c.post(f'{base}excursions/{exc.pk}/assess/', assess, format='json').status_code, 403)
        fix = {'new_value': '3', 'reason': 'x'}
        self.assertEqual(c.post(f'{base}bpr/{bpr.pk}/steps/{step.pk}/correct/', fix, format='json').status_code, 403)
        self.assertEqual(c.post(f'{base}risk-criteria/', {'question': 'q'}, format='json').status_code, 403)
        BatchProductionRecord.objects.filter(pk=bpr.pk).update(status='completed')
        release = {'action': 'released', 'esig_password': 'Secret123!'}
        self.assertEqual(c.post(f'{base}bpr/{bpr.pk}/transition/', release, format='json').status_code, 403)

    def test_still_site_scoped(self):
        other = Site.objects.create(name='Pune Plant', code='PUN')
        mbr = MasterBatchRecord.objects.create(product='P', version='1', site=other, created_by=self.op)
        self.assertEqual(jwt_client(self.ra).get(f'/api/v1/batch-records/mbr/{mbr.pk}/').status_code, 404)

    def test_audit_trail_export_stays_qa_and_admin_only(self):
        self.assertEqual(jwt_client(self.ra).get('/api/v1/audit-trail/').status_code, 403)
