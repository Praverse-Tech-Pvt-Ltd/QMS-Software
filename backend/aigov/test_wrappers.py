"""
Contract tests for the three wrapped AI endpoints: each call writes exactly
one AiOutputRecord, and the response body is identical to what the helper
function returns on its own. Exact AI wording is never asserted.
"""
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from shared.ai import remark_generator
from shared.ai.action_extractor import extract_actions
from shared.ai.questionnaire import get_next_questions
from shared.ai.remark_generator import generate_remark

from .models import AiOutputRecord
from .services import log_ai_output, log_ai_result, remark_model_label

User = get_user_model()
PASSWORD = 'Secret123!'


class WrapperTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='wrapuser', password=PASSWORD, role='QA')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        # Force the template path so responses are deterministic and offline.
        for name in ('LOCAL_LLM_URL', 'ANTHROPIC_KEY'):
            patcher = mock.patch.object(remark_generator, name, '')
            patcher.start()
            self.addCleanup(patcher.stop)


class QuestionnaireWrapperTests(WrapperTestBase):
    PAYLOAD = {'module': 'deviation', 'event_type': 'deviation', 'answers': {}}

    def test_one_record_per_call(self):
        self.client.post('/api/v1/ai/questionnaire/', self.PAYLOAD, format='json')
        self.assertEqual(AiOutputRecord.objects.count(), 1)
        self.client.post('/api/v1/ai/questionnaire/', self.PAYLOAD, format='json')
        self.assertEqual(AiOutputRecord.objects.count(), 2)

    def test_response_shape_unchanged(self):
        response = self.client.post(
            '/api/v1/ai/questionnaire/', self.PAYLOAD, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.data), {'next_questions', 'complete', 'prefill'})
        self.assertEqual(
            response.data, get_next_questions('deviation', 'deviation', {}))

    def test_record_fields(self):
        self.client.post('/api/v1/ai/questionnaire/', self.PAYLOAD, format='json')
        record = AiOutputRecord.objects.get()
        self.assertEqual(record.feature, 'questionnaire')
        self.assertEqual(record.user, self.user)
        self.assertEqual(record.outcome, 'shown')

    def test_validation_error_logs_nothing(self):
        response = self.client.post(
            '/api/v1/ai/questionnaire/', {'event_type': 'x'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {'error': 'module is required'})
        self.assertEqual(AiOutputRecord.objects.count(), 0)


class RemarkWrapperTests(WrapperTestBase):
    PAYLOAD = {
        'module': 'capa', 'record_id': 'CAPA-1', 'approver_role': 'qa',
        'stage': 'review', 'risk_level': 'High', 'summary': 'test summary',
    }

    def test_one_record_per_call(self):
        self.client.post('/api/v1/ai/remark/', self.PAYLOAD, format='json')
        self.assertEqual(AiOutputRecord.objects.count(), 1)

    def test_response_shape_unchanged(self):
        response = self.client.post(
            '/api/v1/ai/remark/', self.PAYLOAD, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.data),
            {'remark_draft', 'sop_citations', 'risk_flags'})
        self.assertIsInstance(response.data['remark_draft'], str)
        self.assertIsInstance(response.data['sop_citations'], list)
        self.assertIsInstance(response.data['risk_flags'], list)
        expected = generate_remark(
            module='capa', record_id='CAPA-1', approver_role='qa',
            stage='review', risk_level='High', summary='test summary')
        self.assertEqual(response.data, expected)

    def test_known_module_logs_source(self):
        self.client.post('/api/v1/ai/remark/', self.PAYLOAD, format='json')
        record = AiOutputRecord.objects.get()
        self.assertEqual(record.feature, 'remark')
        self.assertEqual(record.outcome, 'shown')
        self.assertEqual(len(record.sources), 1)

    def test_unknown_module_logs_no_source_found(self):
        payload = dict(self.PAYLOAD, module='not_a_module')
        response = self.client.post('/api/v1/ai/remark/', payload, format='json')
        self.assertEqual(response.status_code, 200)
        record = AiOutputRecord.objects.get()
        self.assertEqual(record.outcome, 'no source found')
        self.assertEqual(record.sources, [])
        self.assertEqual(response.data['sop_citations'], [])
        self.assertEqual(
            set(response.data),
            {'remark_draft', 'sop_citations', 'risk_flags'})

    @override_settings(AI_STUB_MODEL='stub-label')
    def test_model_label_stub(self):
        self.assertEqual(remark_model_label(), 'stub-label')

    @override_settings(AI_ANTHROPIC_MODEL='anthropic-label')
    def test_model_label_anthropic(self):
        with mock.patch.object(remark_generator, 'ANTHROPIC_KEY', 'k'):
            self.assertEqual(remark_model_label(), 'anthropic-label')

    @override_settings(AI_LOCAL_LLM_MODEL='local-label')
    def test_model_label_local_wins(self):
        with mock.patch.object(remark_generator, 'LOCAL_LLM_URL', 'http://x'), \
                mock.patch.object(remark_generator, 'ANTHROPIC_KEY', 'k'):
            self.assertEqual(remark_model_label(), 'local-label')


class ExtractActionsWrapperTests(WrapperTestBase):
    TEXTS = ['All analysts must be trained before use.']

    def test_one_record_per_call_ephemeral(self):
        response = self.client.post(
            '/api/v1/ai/extract-actions/',
            {'remark_texts': self.TEXTS}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {'actions'})
        self.assertEqual(
            response.data['actions'], extract_actions(self.TEXTS))
        self.assertEqual(AiOutputRecord.objects.count(), 1)

    def test_one_record_per_call_persisted(self):
        response = self.client.post(
            '/api/v1/ai/extract-actions/',
            {'remark_texts': self.TEXTS, 'record_type': 'Audit',
             'record_id': 'audit-wrap'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertIsInstance(response.data, list)
        self.assertEqual(AiOutputRecord.objects.count(), 1)
        self.assertEqual(
            AiOutputRecord.objects.get().feature, 'extract_actions')

    def test_bad_input_logs_nothing(self):
        response = self.client.post(
            '/api/v1/ai/extract-actions/',
            {'remark_texts': 'not a list'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AiOutputRecord.objects.count(), 0)


class LoggingHelperTests(WrapperTestBase):
    def test_outcome_derived_from_sources(self):
        with_sources = log_ai_output(
            user=self.user, feature='f', model='m', prompt_version='v',
            input='q', output='a', sources=[{'doc': 'x'}])
        without = log_ai_output(
            user=self.user, feature='f', model='m', prompt_version='v',
            input={'a': 1}, output={'b': 2})
        self.assertEqual(with_sources.outcome, 'shown')
        self.assertEqual(without.outcome, 'no source found')
        self.assertEqual(without.input, '{"a": 1}')

    def test_log_ai_result_copies_seam_fields(self):
        from shared.ai.seams import sop_answer
        result = sop_answer('what?', self.user)
        record = log_ai_result(
            user=self.user, feature='sop_answer', input='what?', result=result)
        self.assertEqual(record.prompt_version, 'stub-0.1')
        self.assertEqual(record.outcome, 'no source found')
        self.assertEqual(record.output, result.text)
        self.assertEqual(record.model, result.meta['model'])


class OutputIdHeaderTests(WrapperTestBase):
    def test_every_wrapped_endpoint_returns_record_id_header(self):
        calls = [
            ('/api/v1/ai/questionnaire/',
             {'module': 'deviation', 'event_type': 'deviation', 'answers': {}}),
            ('/api/v1/ai/remark/',
             {'module': 'capa', 'record_id': 'C-1', 'stage': 'review'}),
            ('/api/v1/ai/extract-actions/',
             {'remark_texts': ['All analysts must be trained.']}),
            ('/api/v1/ai/extract-actions/',
             {'remark_texts': ['All analysts must be trained.'],
              'record_type': 'Audit', 'record_id': 'a-hdr'}),
        ]
        for url, payload in calls:
            with self.subTest(url=url):
                before = set(
                    AiOutputRecord.objects.values_list('pk', flat=True))
                response = self.client.post(url, payload, format='json')
                new = AiOutputRecord.objects.exclude(pk__in=before)
                self.assertEqual(new.count(), 1)
                self.assertEqual(
                    response['X-AI-Output-Id'], str(new.get().pk))

    def test_error_response_has_no_header(self):
        response = self.client.post(
            '/api/v1/ai/questionnaire/', {}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertNotIn('X-AI-Output-Id', response)

    def test_header_id_can_be_used_to_review(self):
        response = self.client.post(
            '/api/v1/ai/remark/',
            {'module': 'capa', 'record_id': 'C-1', 'stage': 'review'},
            format='json')
        url = f"/api/v1/aigov/outputs/{response['X-AI-Output-Id']}/"
        self.assertEqual(self.client.get(url).status_code, 200)
