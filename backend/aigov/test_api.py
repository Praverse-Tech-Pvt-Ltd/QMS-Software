from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Site
from core.models import AuditLog

from .models import AiOutputRecord, AiReview

User = get_user_model()
PASSWORD = 'Secret123!'


class ApiTestBase(TestCase):
    def setUp(self):
        self.site_a = Site.objects.create(name='Plant A', code='PA')
        self.site_b = Site.objects.create(name='Plant B', code='PB')
        self.qa_a = User.objects.create_user(
            username='qa_a', password=PASSWORD, role='QA', site=self.site_a)
        self.qa_b = User.objects.create_user(
            username='qa_b', password=PASSWORD, role='QA', site=self.site_b)
        self.viewer_a = User.objects.create_user(
            username='viewer_a', password=PASSWORD, role='Viewer',
            site=self.site_a)
        self.other_viewer_a = User.objects.create_user(
            username='viewer_a2', password=PASSWORD, role='Viewer',
            site=self.site_a)
        self.admin = User.objects.create_user(
            username='admin1', password=PASSWORD, role='Admin')
        self.client = APIClient()

    def login(self, user):
        self.client.force_authenticate(user)

    def make_record(self, user=None, **overrides):
        user = user or self.viewer_a
        defaults = dict(
            user=user, created_by=user, feature='remark', model='m',
            prompt_version='v1', input='in', sources=[{'c': 'x'}],
            output='Original text.\n', outcome='shown')
        defaults.update(overrides)
        return AiOutputRecord.objects.create(**defaults)

    def review_url(self, record):
        return f'/api/v1/aigov/outputs/{record.pk}/review/'


class OutputReadTests(ApiTestBase):
    def test_requires_authentication(self):
        self.assertEqual(
            self.client.get('/api/v1/aigov/outputs/').status_code, 401)
        self.assertEqual(
            self.client.get('/api/v1/aigov/reviews/').status_code, 401)

    def test_qa_sees_site_outputs_only(self):
        mine = self.make_record()
        other = self.make_record(user=self.qa_b)
        self.login(self.qa_a)
        response = self.client.get('/api/v1/aigov/outputs/')
        self.assertEqual(response.status_code, 200)
        ids = [r['id'] for r in response.data]
        self.assertIn(str(mine.pk), ids)
        self.assertNotIn(str(other.pk), ids)

    def test_cross_site_detail_is_404(self):
        other = self.make_record(user=self.qa_b)
        self.login(self.qa_a)
        response = self.client.get(f'/api/v1/aigov/outputs/{other.pk}/')
        self.assertEqual(response.status_code, 404)

    def test_non_qa_sees_only_own_outputs(self):
        mine = self.make_record(user=self.viewer_a)
        theirs = self.make_record(user=self.other_viewer_a)
        self.login(self.viewer_a)
        ids = [r['id'] for r in self.client.get('/api/v1/aigov/outputs/').data]
        self.assertEqual(ids, [str(mine.pk)])
        self.assertEqual(
            self.client.get(f'/api/v1/aigov/outputs/{theirs.pk}/').status_code,
            404)

    def test_admin_sees_all_sites_and_can_filter(self):
        self.make_record()
        self.make_record(user=self.qa_b, feature='questionnaire')
        self.login(self.admin)
        self.assertEqual(len(self.client.get('/api/v1/aigov/outputs/').data), 2)
        filtered = self.client.get(
            '/api/v1/aigov/outputs/', {'site': self.site_b.pk})
        self.assertEqual(len(filtered.data), 1)
        by_feature = self.client.get(
            '/api/v1/aigov/outputs/', {'feature': 'remark'})
        self.assertEqual(len(by_feature.data), 1)
        by_outcome = self.client.get(
            '/api/v1/aigov/outputs/', {'outcome': 'no source found'})
        self.assertEqual(len(by_outcome.data), 0)

    def test_new_output_is_pending_review(self):
        record = self.make_record()
        self.login(self.qa_a)
        data = self.client.get(f'/api/v1/aigov/outputs/{record.pk}/').data
        self.assertEqual(data['review_status'], 'pending')
        self.assertEqual(data['review_count'], 0)

    def test_records_cannot_be_written_or_deleted_via_api(self):
        record = self.make_record()
        self.login(self.admin)
        url = f'/api/v1/aigov/outputs/{record.pk}/'
        self.assertEqual(self.client.put(url, {}, format='json').status_code, 405)
        self.assertEqual(
            self.client.patch(url, {'output': 'x'}, format='json').status_code,
            405)
        self.assertEqual(self.client.delete(url).status_code, 405)
        self.assertEqual(
            self.client.post('/api/v1/aigov/outputs/', {}, format='json')
            .status_code, 405)
        record.refresh_from_db()
        self.assertEqual(record.output, 'Original text.\n')


class ReviewCreateTests(ApiTestBase):
    def post_review(self, record, **payload):
        payload.setdefault('esig_password', PASSWORD)
        return self.client.post(
            self.review_url(record), payload, format='json')

    def test_edit_review_created_with_server_side_fields(self):
        record = self.make_record()
        self.login(self.qa_a)
        response = self.post_review(
            record, decision='edit', final_text='Edited text.\n',
            reviewer=self.admin.pk, site=self.site_b.pk, diff='forged')
        self.assertEqual(response.status_code, 201)
        review = AiReview.objects.get()
        self.assertEqual(review.reviewer, self.qa_a)
        self.assertEqual(review.created_by, self.qa_a)
        self.assertEqual(review.site, self.site_a)
        self.assertNotEqual(review.diff, 'forged')
        self.assertIn('+Edited text.', review.diff)
        self.assertIn('-Original text.', review.diff)
        self.assertEqual(response.data['reviewer'], self.qa_a.pk)

    def test_accept_and_reject(self):
        record = self.make_record()
        self.login(self.qa_a)
        accept = self.post_review(record, decision='accept')
        self.assertEqual(accept.status_code, 201)
        self.assertEqual(accept.data['final_text'], 'Original text.\n')
        reject = self.post_review(record, decision='reject')
        self.assertEqual(reject.status_code, 201)
        self.assertEqual(reject.data['final_text'], '')

    def test_review_status_follows_latest_decision(self):
        record = self.make_record()
        self.login(self.qa_a)
        self.post_review(record, decision='accept')
        self.post_review(record, decision='reject')
        data = self.client.get(f'/api/v1/aigov/outputs/{record.pk}/').data
        self.assertEqual(data['review_status'], 'reject')
        self.assertEqual(data['review_count'], 2)

    def test_esignature_required_and_verified(self):
        record = self.make_record()
        self.login(self.qa_a)
        missing = self.client.post(
            self.review_url(record), {'decision': 'accept'}, format='json')
        self.assertEqual(missing.status_code, 400)
        wrong = self.post_review(
            record, decision='accept', esig_password='wrong')
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(AiReview.objects.count(), 0)

    def test_validation_errors(self):
        record = self.make_record()
        self.login(self.qa_a)
        self.assertEqual(
            self.post_review(record, decision='bogus').status_code, 400)
        self.assertEqual(
            self.post_review(record, decision='edit').status_code, 400)
        self.assertEqual(
            self.post_review(
                record, decision='edit', final_text='   ').status_code, 400)
        self.assertEqual(AiReview.objects.count(), 0)

    def test_non_qa_cannot_review(self):
        record = self.make_record()
        self.login(self.viewer_a)
        response = self.post_review(record, decision='accept')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AiReview.objects.count(), 0)

    def test_cannot_review_other_site_output(self):
        record = self.make_record(user=self.qa_b)
        self.login(self.qa_a)
        response = self.post_review(record, decision='accept')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(AiReview.objects.count(), 0)

    def test_review_writes_audit_log(self):
        record = self.make_record()
        self.login(self.qa_a)
        self.post_review(record, decision='accept')
        self.post_review(record, decision='reject')
        review_logs = AuditLog.objects.filter(
            content_type__model='aireview').order_by('timestamp')
        self.assertEqual(
            [log.action for log in review_logs], ['APPROVE', 'REJECT'])
        log = review_logs[0]
        self.assertEqual(log.user, self.qa_a)
        self.assertEqual(log.changes['output_record'], str(record.pk))

    def test_review_does_not_change_output_record(self):
        record = self.make_record()
        self.login(self.qa_a)
        self.post_review(record, decision='edit', final_text='Changed.')
        record.refresh_from_db()
        self.assertEqual(record.output, 'Original text.\n')

    def test_review_history_recorded(self):
        record = self.make_record()
        self.login(self.qa_a)
        self.post_review(record, decision='accept')
        review = AiReview.objects.get()
        self.assertEqual(review.history.count(), 1)


class ReviewReadTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.record = self.make_record()
        self.review = AiReview.objects.create(
            output_record=self.record, decision='accept',
            reviewer=self.qa_a, created_by=self.qa_a)

    def test_reviews_for_output(self):
        self.login(self.qa_a)
        response = self.client.get(
            f'/api/v1/aigov/outputs/{self.record.pk}/reviews/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['reviewer_username'], 'qa_a')

    def test_review_list_site_scoped(self):
        self.login(self.qa_b)
        self.assertEqual(
            len(self.client.get('/api/v1/aigov/reviews/').data), 0)
        self.login(self.qa_a)
        self.assertEqual(
            len(self.client.get('/api/v1/aigov/reviews/').data), 1)

    def test_output_owner_can_see_review_but_not_others(self):
        self.login(self.viewer_a)
        self.assertEqual(
            len(self.client.get('/api/v1/aigov/reviews/').data), 1)
        self.login(self.other_viewer_a)
        self.assertEqual(
            len(self.client.get('/api/v1/aigov/reviews/').data), 0)

    def test_reviews_are_read_only_via_api(self):
        self.login(self.admin)
        url = f'/api/v1/aigov/reviews/{self.review.pk}/'
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 405)
        self.assertEqual(
            self.client.patch(url, {'decision': 'reject'}, format='json')
            .status_code, 405)
        self.assertEqual(
            self.client.post('/api/v1/aigov/reviews/', {}, format='json')
            .status_code, 405)


class AiEndpointToReviewFlowTests(ApiTestBase):
    """An AI endpoint call produces a record that stays pending until reviewed."""

    def test_remark_output_awaits_human_review(self):
        self.login(self.qa_a)
        self.client.post('/api/v1/ai/remark/', {
            'module': 'capa', 'record_id': 'C-1', 'stage': 'review'},
            format='json')
        record = AiOutputRecord.objects.get()
        self.assertEqual(record.site, self.site_a)
        data = self.client.get(f'/api/v1/aigov/outputs/{record.pk}/').data
        self.assertEqual(data['review_status'], 'pending')
