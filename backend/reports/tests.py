from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from complaints.models import Complaint

User = get_user_model()


class SPCTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='spcqa', password='Secret123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_invalid_metric_returns_400(self):
        response = self.client.get('/api/v1/reports/spc/', {'metric': 'not_a_real_metric'})
        self.assertEqual(response.status_code, 400)

    def test_default_metric_returns_expected_shape(self):
        response = self.client.get('/api/v1/reports/spc/')
        self.assertEqual(response.status_code, 200)
        for key in ('values', 'dates', 'mean', 'ucl', 'lcl'):
            self.assertIn(key, response.data)
        self.assertEqual(len(response.data['values']), 12)
        self.assertEqual(len(response.data['dates']), 12)

    def test_months_param_controls_series_length(self):
        response = self.client.get('/api/v1/reports/spc/', {'months': 6})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['values']), 6)

    def test_complaint_rate_counts_complaints_in_current_month(self):
        today = timezone.localdate()
        Complaint.objects.create(
            received_date=today, complainant_type='customer', product='Paracetamol',
            description='x', severity='minor',
            created_by=self.user, modified_by=self.user,
        )
        response = self.client.get('/api/v1/reports/spc/', {'metric': 'complaint_rate', 'months': 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['values'], [1])

    def test_complaint_rate_filters_by_product(self):
        today = timezone.localdate()
        Complaint.objects.create(
            received_date=today, complainant_type='customer', product='Paracetamol',
            description='x', severity='minor',
            created_by=self.user, modified_by=self.user,
        )
        Complaint.objects.create(
            received_date=today, complainant_type='customer', product='Amoxicillin',
            description='x', severity='minor',
            created_by=self.user, modified_by=self.user,
        )
        response = self.client.get('/api/v1/reports/spc/', {
            'metric': 'complaint_rate', 'months': 1, 'product': 'Paracetamol',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['values'], [1])

    def test_ucl_never_below_lcl_and_lcl_not_negative(self):
        response = self.client.get('/api/v1/reports/spc/', {'metric': 'deviation_rate'})
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data['ucl'], response.data['lcl'])
        self.assertGreaterEqual(response.data['lcl'], 0)


class ReportsUrlContractTests(TestCase):
    """WP4: every reports endpoint is mounted under /api/v1/reports/ — never /api/reports/."""

    def setUp(self):
        self.user = User.objects.create_user(username='rptroute', password='Secret123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_named_routes_resolve_under_v1(self):
        import uuid
        from django.urls import reverse
        pk = uuid.uuid4()
        self.assertEqual(reverse('management-review'), '/api/v1/reports/management-review/')
        self.assertEqual(reverse('apqr-generate'), '/api/v1/reports/apqr/generate/')
        self.assertEqual(reverse('apqr-detail', args=[pk]), f'/api/v1/reports/apqr/{pk}/')
        self.assertEqual(reverse('apqr-export', args=[pk]), f'/api/v1/reports/apqr/{pk}/export/')
        self.assertEqual(reverse('reports-spc'), '/api/v1/reports/spc/')

    def test_unversioned_paths_are_404(self):
        for path in ('/api/reports/management-review/', '/api/reports/spc/', '/api/reports/apqr/generate/'):
            self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_versioned_paths_respond(self):
        self.assertEqual(self.client.get('/api/v1/reports/management-review/').status_code, 200)
        self.assertEqual(self.client.get('/api/v1/reports/spc/').status_code, 200)

    def test_apqr_list_endpoint_does_not_exist(self):
        # The frontend's listAPQR() calls GET /reports/apqr/ - the backend has no list route.
        self.assertEqual(self.client.get('/api/v1/reports/apqr/').status_code, 404)


class ManagementReviewContractTests(TestCase):
    """
    WP4: GET /api/v1/reports/management-review/ must satisfy the frontend's
    ManagementReviewKPIs shape (period + 7 nested sections) while keeping the
    legacy flat `kpis` block that the PDF export reads.
    """

    SECTION_KEYS = {
        'deviations': {'total', 'open', 'overdue'},
        'capas': {'total', 'open', 'overdue'},
        'audits': {'total', 'open_findings', 'critical_findings'},
        'complaints': {'total', 'critical', 'overdue'},
        'risks': {'total', 'critical', 'high'},
        'training': {'total_assignments', 'overdue', 'compliance_rate'},
        'suppliers': {'total', 'expiring_soon'},
    }
    LEGACY_KPI_KEYS = {
        'open_capas', 'overdue_complaints', 'open_oos', 'open_findings',
        'expiring_suppliers', 'open_ncs',
    }

    def setUp(self):
        self.user = User.objects.create_user(username='mrqa', password='Secret123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = '/api/v1/reports/management-review/'

    def _seed(self):
        from datetime import timedelta
        from audits.models import Audit, Finding
        from quality.models import Capa, Deviation
        from risk.models import Risk
        from suppliers.models import Supplier
        from training.models import TrainingAssignment, TrainingPlan

        u, today = self.user, date.today()
        kw = dict(created_by=u, modified_by=u)
        Deviation.objects.create(title='D1', description='d', raised_by=u, department='QC',
                                 occurrence_date=today, status='INVESTIGATION')
        Deviation.objects.create(title='D2', description='d', raised_by=u, department='QC',
                                 occurrence_date=today, status='CLOSED')
        Capa.objects.create(title='C1', description='d', department='QC', action_type='CORRECTIVE',
                            status='IMPLEMENTATION', due_date=today - timedelta(days=3))
        Capa.objects.create(title='C2', description='d', department='QC', action_type='CORRECTIVE',
                            status='PLANNING', due_date=today + timedelta(days=30))
        Capa.objects.create(title='C3', description='d', department='QC', action_type='CORRECTIVE',
                            status='VERIFIED', due_date=today - timedelta(days=10))
        audit = Audit.objects.create(type='internal', scope='s', lead_auditor=u,
                                     auditee_department='QC', **kw)
        Finding.objects.create(audit=audit, severity='critical', description='f', status='open', **kw)
        Finding.objects.create(audit=audit, severity='minor', description='f', status='open', **kw)
        Finding.objects.create(audit=audit, severity='critical', description='f', status='closed', **kw)
        Complaint.objects.create(received_date=today, complainant_type='customer', product='P',
                                 description='x', severity='critical', status='new',
                                 response_deadline=today - timedelta(days=1), **kw)
        Complaint.objects.create(received_date=today, complainant_type='customer', product='P',
                                 description='x', severity='minor', status='closed', **kw)
        # RPN 125 -> Critical, RPN 60 -> High, RPN 8 -> Low
        for s, o, d in ((5, 5, 5), (5, 4, 3), (2, 2, 2)):
            Risk.objects.create(category='process', description='r', potential_effect='e',
                                severity=s, occurrence=o, detection=d, owner=u, **kw)
        plan = TrainingPlan.objects.create(title='GMP', description='d', department='QC', trainer='T')
        TrainingAssignment.objects.create(plan=plan, user=u, due_date=today + timedelta(days=5),
                                          status='COMPLETED')
        TrainingAssignment.objects.create(plan=plan, user=u, due_date=today - timedelta(days=2),
                                          status='PENDING')
        Supplier.objects.create(name='S1', category='raw_material', country='IN', status='qualified',
                                expiry_date=today + timedelta(days=10), **kw)
        Supplier.objects.create(name='S2', category='raw_material', country='IN', status='qualified',
                                expiry_date=today + timedelta(days=400), **kw)

    def test_empty_database_returns_full_structure_with_zeroes(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(set(data.keys()), {'kpis', 'period_start', 'period_end', *self.SECTION_KEYS})
        for section, keys in self.SECTION_KEYS.items():
            self.assertEqual(set(data[section].keys()), keys, section)
        self.assertEqual(set(data['kpis'].keys()), self.LEGACY_KPI_KEYS)
        self.assertEqual(data['capas']['total'], 0)
        # No assignments -> rate is undefined, not a fabricated 0/100.
        self.assertIsNone(data['training']['compliance_rate'])

    def test_period_defaults_and_params_are_iso_dates(self):
        data = self.client.get(self.url).data
        self.assertEqual(data['period_end'], date.today().isoformat())
        self.assertEqual(data['period_start'], date(date.today().year, 1, 1).isoformat())
        custom = self.client.get(self.url, {'period_start': '2026-01-01', 'period_end': '2026-03-31'}).data
        self.assertEqual((custom['period_start'], custom['period_end']), ('2026-01-01', '2026-03-31'))

    def test_invalid_period_returns_400(self):
        self.assertEqual(self.client.get(self.url, {'period_start': 'nope'}).status_code, 400)
        response = self.client.get(self.url, {'period_start': '2026-05-01', 'period_end': '2026-01-01'})
        self.assertEqual(response.status_code, 400)

    def test_values_match_seeded_records_and_are_ints(self):
        self._seed()
        # Explicit period end so the assignment due in 5 days falls inside the period.
        end = (date.today() + timedelta(days=60)).isoformat()
        data = self.client.get(self.url, {'period_end': end}).data
        self.assertEqual(data['deviations'], {'total': 2, 'open': 1, 'overdue': None})
        self.assertEqual(data['capas'], {'total': 3, 'open': 2, 'overdue': 1})
        self.assertEqual(data['audits'], {'total': 1, 'open_findings': 2, 'critical_findings': 1})
        self.assertEqual(data['complaints'], {'total': 2, 'critical': 1, 'overdue': 1})
        self.assertEqual(data['risks'], {'total': 3, 'critical': 1, 'high': 1})
        self.assertEqual(data['training']['total_assignments'], 2)
        self.assertEqual(data['training']['overdue'], 1)
        self.assertEqual(data['training']['compliance_rate'], 50.0)
        self.assertEqual(data['suppliers'], {'total': 2, 'expiring_soon': 1})
        for section in ('capas', 'audits', 'complaints', 'risks', 'suppliers'):
            for value in data[section].values():
                self.assertIsInstance(value, int, section)

    def test_legacy_kpis_block_unchanged(self):
        self._seed()
        kpis = self.client.get(self.url).data['kpis']
        self.assertEqual(kpis['open_capas'], 2)
        self.assertEqual(kpis['open_findings'], 2)
        self.assertEqual(kpis['overdue_complaints'], 1)
        self.assertEqual(kpis['expiring_suppliers'], 1)

    def test_pdf_export_still_works(self):
        response = self.client.get(self.url, {'format': 'pdf'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_requires_authentication(self):
        self.assertIn(APIClient().get(self.url).status_code, (401, 403))
