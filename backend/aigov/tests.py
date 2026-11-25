from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from accounts.models import Site

from .admin import AiOutputRecordAdmin, AiReviewAdmin
from .models import AiOutputRecord, AiReview, ImmutableRecordError

User = get_user_model()
PASSWORD = 'Secret123!'


class AigovTestBase(TestCase):
    def setUp(self):
        self.site = Site.objects.create(name='Plant A', code='PA')
        self.user = User.objects.create_user(
            username='aiuser', password=PASSWORD, site=self.site)
        self.reviewer = User.objects.create_user(
            username='aireviewer', password=PASSWORD)

    def make_record(self, **overrides):
        defaults = dict(
            user=self.user,
            created_by=self.user,
            feature='sop_qa',
            model='test-model',
            prompt_version='v1',
            input='What is the gowning order?',
            sources=[{'doc': 'SOP-001', 'section': '4.2'}],
            output='Gown up in order A, B, C.\n',
            outcome=AiOutputRecord.OUTCOME_SHOWN,
        )
        defaults.update(overrides)
        return AiOutputRecord.objects.create(**defaults)


class AiOutputRecordImmutabilityTests(AigovTestBase):
    def test_cannot_edit_via_save(self):
        record = self.make_record()
        record.output = 'tampered'
        with self.assertRaises(ImmutableRecordError):
            record.save()
        record.refresh_from_db()
        self.assertEqual(record.output, 'Gown up in order A, B, C.\n')

    def test_cannot_edit_via_save_update_fields(self):
        record = self.make_record()
        with self.assertRaises(ImmutableRecordError):
            record.save(update_fields=['output'])

    def test_cannot_delete_instance(self):
        record = self.make_record()
        with self.assertRaises(ImmutableRecordError):
            record.delete()
        self.assertTrue(AiOutputRecord.objects.filter(pk=record.pk).exists())

    def test_cannot_soft_delete(self):
        record = self.make_record()
        with self.assertRaises(ImmutableRecordError):
            record.soft_delete(self.user)
        record.refresh_from_db()
        self.assertTrue(record.is_active)

    def test_queryset_update_blocked(self):
        self.make_record()
        with self.assertRaises(ImmutableRecordError):
            AiOutputRecord.objects.all().update(output='x')
        with self.assertRaises(ImmutableRecordError):
            AiOutputRecord.objects.update_or_create(
                feature='sop_qa', defaults={'output': 'x'})

    def test_queryset_bulk_update_blocked(self):
        record = self.make_record()
        with self.assertRaises(ImmutableRecordError):
            AiOutputRecord.objects.bulk_update([record], ['output'])

    def test_queryset_delete_blocked(self):
        self.make_record()
        with self.assertRaises(ImmutableRecordError):
            AiOutputRecord.objects.all().delete()
        self.assertEqual(AiOutputRecord.objects.count(), 1)

    def test_filtered_queryset_delete_blocked(self):
        self.make_record()
        with self.assertRaises(ImmutableRecordError):
            AiOutputRecord.objects.filter(feature='sop_qa').delete()

    def test_admin_is_read_only(self):
        request = RequestFactory().get('/')
        request.user = User.objects.create_superuser(
            username='root', password=PASSWORD)
        record = self.make_record()
        for model_admin in (
            AiOutputRecordAdmin(AiOutputRecord, admin.site),
            AiReviewAdmin(AiReview, admin.site),
        ):
            self.assertFalse(model_admin.has_add_permission(request))
            self.assertFalse(model_admin.has_change_permission(request))
            self.assertFalse(
                model_admin.has_change_permission(request, record))
            self.assertFalse(model_admin.has_delete_permission(request))
            self.assertFalse(
                model_admin.has_delete_permission(request, record))

    def test_admin_registered(self):
        self.assertIn(AiOutputRecord, admin.site._registry)
        self.assertIn(AiReview, admin.site._registry)


class AiOutputRecordFieldTests(AigovTestBase):
    def test_site_defaults_from_user(self):
        record = self.make_record()
        self.assertEqual(record.site, self.site)

    def test_explicit_site_is_kept(self):
        other = Site.objects.create(name='Plant B', code='PB')
        record = self.make_record(site=other)
        self.assertEqual(record.site, other)

    def test_site_stays_null_when_user_has_none(self):
        record = self.make_record(
            user=self.reviewer, created_by=self.reviewer)
        self.assertIsNone(record.site)

    def test_stores_all_fields(self):
        record = self.make_record()
        record.refresh_from_db()
        self.assertEqual(record.feature, 'sop_qa')
        self.assertEqual(record.model, 'test-model')
        self.assertEqual(record.prompt_version, 'v1')
        self.assertEqual(record.sources[0]['doc'], 'SOP-001')
        self.assertIsNotNone(record.created_at)
        self.assertEqual(record.created_by, self.user)

    def test_no_source_found_outcome(self):
        record = self.make_record(
            sources=[], output='',
            outcome=AiOutputRecord.OUTCOME_NO_SOURCE)
        self.assertEqual(record.outcome, 'no source found')
        self.assertEqual(record.get_outcome_display(), 'No source found')
        self.assertIn('sop_qa', str(record))


class AiReviewTests(AigovTestBase):
    def make_review(self, record, decision, final_text=''):
        return AiReview.objects.create(
            output_record=record, decision=decision, final_text=final_text,
            reviewer=self.reviewer)

    def test_edit_stores_diff(self):
        record = self.make_record()
        review = self.make_review(
            record, 'edit', 'Gown up in order A, C, B.\n')
        review.refresh_from_db()
        self.assertIn('-Gown up in order A, B, C.', review.diff)
        self.assertIn('+Gown up in order A, C, B.', review.diff)
        self.assertEqual(review.reviewer, self.reviewer)

    def test_accept_uses_output_and_empty_diff(self):
        record = self.make_record()
        review = self.make_review(record, 'accept')
        self.assertEqual(review.final_text, record.output)
        self.assertEqual(review.diff, '')

    def test_reject_clears_final_text_and_records_diff(self):
        record = self.make_record()
        review = self.make_review(record, 'reject', 'ignored')
        self.assertEqual(review.final_text, '')
        self.assertIn('-Gown up in order A, B, C.', review.diff)

    def test_edit_without_final_text_rejected(self):
        record = self.make_record()
        with self.assertRaises(ValueError):
            self.make_review(record, 'edit')

    def test_caller_supplied_diff_is_overwritten(self):
        record = self.make_record()
        review = AiReview.objects.create(
            output_record=record, decision='edit',
            final_text='new text', diff='forged', reviewer=self.reviewer)
        self.assertNotEqual(review.diff, 'forged')

    def test_review_inherits_site_and_created_by(self):
        record = self.make_record()
        review = self.make_review(record, 'accept')
        self.assertEqual(review.site, self.site)
        self.assertEqual(review.created_by, self.reviewer)

    def test_review_does_not_modify_output_record(self):
        record = self.make_record()
        self.make_review(record, 'edit', 'changed')
        record.refresh_from_db()
        self.assertEqual(record.output, 'Gown up in order A, B, C.\n')
        self.assertEqual(record.reviews.count(), 1)

    def test_review_str(self):
        record = self.make_record()
        review = self.make_review(record, 'accept')
        self.assertIn('accept', str(review))
