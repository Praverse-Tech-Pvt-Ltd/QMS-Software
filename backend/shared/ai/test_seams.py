from dataclasses import asdict

from django.test import SimpleTestCase, override_settings

from shared.ai import seams
from shared.ai.seams import AiResult

OUTCOMES = {'shown', 'no source found'}


class SeamShapeTests(SimpleTestCase):
    def calls(self):
        return {
            'precedent_search': seams.precedent_search('q', {'module': 'capa'}),
            'sop_answer': seams.sop_answer('q', None),
            'draft_remark': seams.draft_remark({'id': 'R-1'}, 'qa'),
            'draft_document': seams.draft_document('sop', {'title': 'x'}),
            'readiness_narrative': seams.readiness_narrative({'capa': 3}),
        }

    def test_every_seam_returns_valid_ai_result(self):
        for name, result in self.calls().items():
            with self.subTest(seam=name):
                self.assertIsInstance(result, AiResult)
                self.assertIsInstance(result.text, str)
                self.assertTrue(result.text)
                self.assertIsInstance(result.sources, list)
                self.assertIn(result.outcome, OUTCOMES)
                self.assertEqual(result.prompt_version, 'stub-0.1')
                self.assertIsInstance(result.meta, dict)
                self.assertTrue(result.meta['stub'])
                self.assertEqual(result.meta['seam'], name)

    def test_stubs_never_invent_citations(self):
        for name, result in self.calls().items():
            with self.subTest(seam=name):
                self.assertEqual(result.sources, [])
                self.assertEqual(result.outcome, 'no source found')

    def test_templates_say_they_are_templates(self):
        for name in ('draft_remark', 'draft_document', 'readiness_narrative'):
            with self.subTest(seam=name):
                self.assertIn('TEMPLATE', self.calls()[name].text)

    def test_result_is_plain_data(self):
        data = asdict(seams.sop_answer('q'))
        self.assertEqual(
            set(data), {'text', 'sources', 'outcome', 'prompt_version', 'meta'})

    def test_defaults_accept_missing_optional_args(self):
        self.assertIsInstance(seams.precedent_search('q'), AiResult)
        self.assertIsInstance(seams.draft_document('sop'), AiResult)
        self.assertIsInstance(seams.readiness_narrative(), AiResult)
        self.assertIsInstance(seams.draft_remark(object(), ''), AiResult)

    @override_settings(AI_STUB_MODEL='from-settings')
    def test_model_name_comes_from_settings(self):
        self.assertEqual(
            seams.sop_answer('q').meta['model'], 'from-settings')

    def test_record_reference_forms(self):
        class Obj:
            pk = 42
        self.assertIn('42', seams.draft_remark(Obj(), 'qa').text)
        self.assertIn('R-9', seams.draft_remark({'pk': 'R-9'}, 'qa').text)
        self.assertIn('unidentified', seams.draft_remark({}, 'qa').text)
