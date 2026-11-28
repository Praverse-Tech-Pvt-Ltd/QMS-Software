from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Instrument, CalibrationRecord

User = get_user_model()


class InstrumentModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='labqa', password='Secret123!')

    def _make_instrument(self, **overrides):
        defaults = dict(
            name='HPLC System 1',
            calibration_frequency_days=180,
            created_by=self.user,
            modified_by=self.user,
        )
        defaults.update(overrides)
        return Instrument.objects.create(**defaults)

    def test_instrument_id_auto_generated_with_inst_prefix(self):
        instrument = self._make_instrument()
        self.assertTrue(instrument.instrument_id.startswith('INST'))

    def test_next_calibration_date_derived_from_last_calibration_plus_frequency(self):
        instrument = self._make_instrument(last_calibration_date=date(2026, 1, 1))
        self.assertEqual(instrument.next_calibration_date, date(2026, 1, 1) + timedelta(days=180))

    def test_next_calibration_date_none_without_last_calibration(self):
        instrument = self._make_instrument()
        self.assertIsNone(instrument.next_calibration_date)

    def test_soft_delete_raises_not_implemented_error(self):
        instrument = self._make_instrument()
        with self.assertRaises(NotImplementedError):
            instrument.delete()


class InstrumentAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='labapi', password='Secret123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.instrument = Instrument.objects.create(
            name='pH Meter 3', calibration_frequency_days=365, department='QC',
            created_by=self.user, modified_by=self.user,
        )

    def test_record_calibration_without_esig_returns_400(self):
        response = self.client.post(f'/api/v1/laboratory/instruments/{self.instrument.id}/calibrations/', {
            'calibration_date': '2026-07-13',
            'calibration_type': 'external',
            'result': 'pass',
            'next_due_date': '2027-07-13',
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(CalibrationRecord.objects.count(), 0)

    def test_record_calibration_with_correct_password_updates_instrument(self):
        response = self.client.post(f'/api/v1/laboratory/instruments/{self.instrument.id}/calibrations/', {
            'calibration_date': '2026-07-13',
            'calibration_type': 'external',
            'result': 'pass',
            'certificate_number': 'CAL-2026-001',
            'next_due_date': '2027-07-13',
            'esig_password': 'Secret123!',
        }, format='json')
        self.assertEqual(response.status_code, 201)

        self.instrument.refresh_from_db()
        self.assertEqual(self.instrument.last_calibration_date, date(2026, 7, 13))
        self.assertEqual(self.instrument.status, 'active')
        self.assertEqual(
            self.instrument.next_calibration_date,
            date(2026, 7, 13) + timedelta(days=365),
        )

        record = CalibrationRecord.objects.get()
        self.assertIsNotNone(record.esignature)
        self.assertEqual(record.performed_by, self.user)

    def test_failed_calibration_marks_instrument_out_of_service(self):
        response = self.client.post(f'/api/v1/laboratory/instruments/{self.instrument.id}/calibrations/', {
            'calibration_date': '2026-07-13',
            'calibration_type': 'internal',
            'result': 'fail',
            'next_due_date': '2026-08-13',
            'esig_password': 'Secret123!',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.instrument.refresh_from_db()
        self.assertEqual(self.instrument.status, 'out_of_service')

    def test_overdue_endpoint_returns_instruments_due_within_30_days(self):
        self.instrument.last_calibration_date = date.today() - timedelta(days=360)
        self.instrument.calibration_frequency_days = 365
        self.instrument.save()

        other = Instrument.objects.create(
            name='Balance 1', calibration_frequency_days=365,
            last_calibration_date=date.today(),
            created_by=self.user, modified_by=self.user,
        )

        response = self.client.get('/api/v1/laboratory/instruments/overdue/')
        self.assertEqual(response.status_code, 200)
        ids = [r['id'] for r in response.data]
        self.assertIn(str(self.instrument.id), ids)
        self.assertNotIn(str(other.id), ids)


class LabSampleContractTests(TestCase):
    """
    WP4 contract tests for /api/v1/laboratory/samples/ and /test-requests/.

    The backend field names (product, batch_lot, assigned_analyst, ...) are the
    canonical contract; the frontend maps to them (docs/FRONTEND_CONTRACT_FIXES.md).
    These tests pin the exact response shape so drift on either side is caught.
    """

    SAMPLE_KEYS = {
        'id', 'sample_number', 'product', 'batch_lot', 'sample_type',
        'sample_type_display', 'received_date', 'received_by', 'status',
        'status_display', 'created_at', 'updated_at', 'test_requests',
    }
    TEST_REQUEST_KEYS = {
        'id', 'sample', 'test_name', 'method', 'assigned_analyst',
        'due_date', 'status', 'status_display', 'result',
    }
    RESULT_KEYS = {
        'id', 'test_request', 'parameter', 'result_value', 'unit',
        'specification_lower', 'specification_upper',
        'pass_fail', 'entered_by', 'entered_at',
    }

    def setUp(self):
        from .models import Sample, TestRequest
        self.user = User.objects.create_user(username='labcontract', password='Secret123!')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.sample = Sample.objects.create(
            product='Paracetamol 500mg', batch_lot='B-2026-014', sample_type='finished',
            received_date=date(2026, 7, 1), received_by=self.user,
            created_by=self.user, modified_by=self.user,
        )
        self.test_request = TestRequest.objects.create(
            sample=self.sample, test_name='Assay', method='HPLC-01',
            assigned_analyst=self.user, due_date=date(2026, 7, 10),
            created_by=self.user, modified_by=self.user,
        )
        self.base = '/api/v1/laboratory'

    def _add_result(self, value='101.5'):
        return self.client.post(f'{self.base}/samples/{self.sample.id}/results/', {
            'test_request_id': str(self.test_request.id),
            'result_value': value, 'unit': '%',
            'specification_lower': '95.0', 'specification_upper': '105.0',
        }, format='json')

    def test_sample_list_is_unpaginated_array_with_exact_fields(self):
        response = self.client.get(f'{self.base}/samples/')
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data, list)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(set(response.data[0].keys()), self.SAMPLE_KEYS)

    def test_sample_field_values_and_types(self):
        data = self.client.get(f'{self.base}/samples/{self.sample.id}/').data
        self.assertEqual(data['product'], 'Paracetamol 500mg')
        self.assertEqual(data['batch_lot'], 'B-2026-014')
        self.assertEqual(data['received_date'], '2026-07-01')
        self.assertTrue(data['sample_number'])
        self.assertIsInstance(data['test_requests'], list)
        # Frontend-only names must NOT silently appear (would mask the mismatch).
        for legacy in ('product_name', 'batch_number', 'expiry_date'):
            self.assertNotIn(legacy, data)

    def test_sample_create_uses_product_and_batch_lot(self):
        response = self.client.post(f'{self.base}/samples/', {
            'product': 'Ibuprofen 200mg', 'batch_lot': 'B-77', 'sample_type': 'raw_material',
            'received_date': '2026-07-02',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['product'], 'Ibuprofen 200mg')
        # The legacy frontend names are not accepted as substitutes.
        bad = self.client.post(f'{self.base}/samples/', {
            'product_name': 'X', 'batch_number': 'Y', 'sample_type': 'raw_material',
            'received_date': '2026-07-02',
        }, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertIn('product', bad.data)
        self.assertIn('batch_lot', bad.data)

    def test_test_request_contract(self):
        data = self.client.get(f'{self.base}/test-requests/{self.test_request.id}/').data
        self.assertEqual(set(data.keys()), self.TEST_REQUEST_KEYS)
        self.assertEqual(data['sample'], self.sample.id)
        self.assertEqual(data['assigned_analyst'], self.user.pk)
        self.assertEqual(data['due_date'], '2026-07-10')
        self.assertIsNone(data['result'])  # nullable until a result is entered
        self.assertNotIn('request_number', data)
        self.assertNotIn('results', data)

    def test_nested_test_request_inside_sample_matches_standalone(self):
        nested = self.client.get(f'{self.base}/samples/{self.sample.id}/').data['test_requests'][0]
        self.assertEqual(set(nested.keys()), self.TEST_REQUEST_KEYS)

    def test_add_result_response_and_result_contract(self):
        response = self._add_result()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data.keys()), {'result', 'pass_fail', 'oos_triggered', 'oos_id'})
        self.assertEqual(set(response.data['result'].keys()), self.RESULT_KEYS)
        result = response.data['result']
        self.assertEqual(str(result['test_request']), str(self.test_request.id))
        self.assertEqual(result['parameter'], 'Assay')  # derived from the test request
        self.assertEqual(result['pass_fail'], 'pass')
        self.assertIs(response.data['oos_triggered'], False)
        self.assertIsNone(response.data['oos_id'])

    def test_failing_result_flags_oos(self):
        response = self._add_result(value='120.0')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['pass_fail'], 'fail')
        self.assertIs(response.data['oos_triggered'], True)

    def test_result_nested_under_test_request_after_entry(self):
        self._add_result()
        data = self.client.get(f'{self.base}/test-requests/{self.test_request.id}/').data
        self.assertEqual(set(data['result'].keys()), self.RESULT_KEYS)

    def test_legacy_unversioned_path_is_not_routed(self):
        self.assertEqual(self.client.get('/api/laboratory/samples/').status_code, 404)
