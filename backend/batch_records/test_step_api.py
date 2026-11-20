from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Site
from batch_records.models import MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client
from quality.models import ChangeControl

User = get_user_model()
BASE = '/api/v1/batch-records/mbr/'


class StepEditingTests(TestCase):
    """Steps of a draft MBR / revision can be edited through the API; approved ones cannot."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.prod = User.objects.create_user(username='prod', password='Secret123!', role='Production', site=self.site)
        self.qa = User.objects.create_user(username='qa', password='Secret123!', role='QA Manager', site=self.site)
        self.viewer = User.objects.create_user(username='view', password='Secret123!', role='Viewer', site=self.site)
        self.mbr = MasterBatchRecord.objects.create(product='Metformin', version='1', site=self.site, created_by=self.prod)
        self.url = f'{BASE}{self.mbr.pk}/steps/'

    def c(self, user=None):
        return jwt_client(user or self.prod)

    def add(self, **body):
        return self.c().post(self.url, dict({'description': 'Compression', 'step_number': 1}, **body), format='json')

    # --- add / list ---
    def test_add_and_list_steps_and_auto_number(self):
        self.assertEqual(self.add().status_code, 201)
        r = self.c().post(self.url, {'description': 'Coating'}, format='json')       # no number: next one
        self.assertEqual((r.status_code, r.data['step_number']), (201, 2))
        listed = self.c(self.viewer).get(self.url)                                   # anyone signed in may read
        self.assertEqual([s['description'] for s in listed.data], ['Compression', 'Coating'])

    def test_validation_errors_are_400_not_500(self):
        self.add()
        cases = [
            {'step_number': 1},                                      # duplicate number
            {'step_number': 0},
            {'step_number': 'x'},
            {'description': '   '},
            {'description': ''},
            {'is_critical': True, 'step_number': 2},                 # critical without e-signature
            {'expected_range': 'x' * 201, 'step_number': 3},
        ]
        for body in cases:
            r = self.add(**body)
            self.assertEqual(r.status_code, 400, (body, r.content))
        self.assertEqual(self.c().post(self.url, [1], format='json').status_code, 400)
        self.assertEqual(self.mbr.steps.count(), 1)

    def test_critical_step_with_esignature_ok(self):
        self.assertEqual(self.add(is_critical=True, esig_required=True).status_code, 201)

    # --- edit / delete ---
    def test_edit_and_delete_draft_step(self):
        step_id = self.add().data['id']
        url = f'{self.url}{step_id}/'
        r = self.c().patch(url, {'description': 'Compression (revised)', 'expected_range': '95-105'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(MBRStep.objects.get(pk=step_id).expected_range, '95-105')
        self.assertEqual(self.c().put(url, {'step_number': 1, 'description': 'Put', 'is_critical': False}, format='json').status_code, 200)
        self.assertEqual(self.c().patch(url, {'is_critical': True}, format='json').status_code, 400)   # needs esig_required
        self.assertEqual(self.c().delete(url).status_code, 204)
        self.assertFalse(MBRStep.objects.filter(pk=step_id).exists())

    def test_cannot_renumber_onto_an_existing_step(self):
        self.add()
        second = self.add(step_number=2, description='Two').data['id']
        r = self.c().patch(f'{self.url}{second}/', {'step_number': 1}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.c().patch(f'{self.url}{second}/', {'step_number': 2, 'description': 'same number ok'}, format='json').status_code, 200)

    def test_step_of_another_mbr_is_404(self):
        other = MasterBatchRecord.objects.create(product='Other', version='1', site=self.site, created_by=self.prod)
        foreign = MBRStep.objects.create(mbr=other, step_number=1, description='x')
        self.assertEqual(self.c().patch(f'{self.url}{foreign.pk}/', {'description': 'y'}, format='json').status_code, 404)
        self.assertEqual(self.c().delete(f'{self.url}{foreign.pk}/').status_code, 404)

    # --- who may / audit ---
    def test_viewer_cannot_change_steps(self):
        step_id = self.add().data['id']
        self.assertEqual(self.c(self.viewer).post(self.url, {'description': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.c(self.viewer).patch(f'{self.url}{step_id}/', {'description': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.c(self.viewer).delete(f'{self.url}{step_id}/').status_code, 403)

    def test_other_site_cannot_touch_steps(self):
        other_site = Site.objects.create(name='Pune Plant', code='PUN')
        outsider = User.objects.create_user(username='o', password='Secret123!', role='Production', site=other_site)
        self.assertEqual(self.c(outsider).get(self.url).status_code, 404)
        self.assertEqual(self.c(outsider).post(self.url, {'description': 'x'}, format='json').status_code, 404)

    def test_changes_are_audited_in_step_and_mbr_history_with_the_user(self):
        step_id = self.add().data['id']
        url = f'{self.url}{step_id}/'
        self.c().patch(url, {'description': 'edited'}, format='json')
        self.c().delete(url)
        types = list(MBRStep.history.filter(id=step_id).order_by('history_id').values_list('history_type', 'history_user'))
        self.assertEqual(types, [('+', self.prod.pk), ('~', self.prod.pk), ('-', self.prod.pk)])
        mbr_users = set(self.mbr.history.exclude(history_user=None).values_list('history_user', flat=True))
        self.assertEqual(mbr_users, {self.prod.pk})
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.modified_by, self.prod)

    def test_step_editor_counts_as_author_and_cannot_approve(self):
        self.add()
        self.c(self.qa).patch(f'{self.url}{self.mbr.steps.first().pk}/', {'description': 'QA tweak'}, format='json')
        r = self.c(self.qa).post(f'{BASE}{self.mbr.pk}/transition/', {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(r.status_code, 403)

    # --- locking ---
    def test_approved_and_obsolete_mbr_steps_are_locked(self):
        step_id = self.add().data['id']
        for status in ('approved', 'obsolete'):
            MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status=status)
            url = f'{self.url}{step_id}/'
            self.assertEqual(self.add(step_number=9).status_code, 409, status)
            self.assertEqual(self.c().patch(url, {'description': 'x'}, format='json').status_code, 409, status)
            self.assertEqual(self.c().delete(url).status_code, 409, status)
            self.assertEqual(self.c().get(url).status_code, 200, status)            # still readable
        self.assertEqual(MBRStep.objects.get(pk=step_id).description, 'Compression')

    # --- the point of it all: edit a revision's steps, then approve it ---
    def test_full_revision_flow_with_changed_step(self):
        self.add(description='Compression', step_number=1)
        self.add(description='Packing', step_number=2)
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        cc = ChangeControl.objects.create(title='t', description='d', justification='j', department='P',
                                          initiator=self.prod, status='IMPLEMENTATION')
        r = self.c().post(f'{BASE}{self.mbr.pk}/revise/', {
            'new_version': '2', 'revision_reason': 'Add in-process check', 'impact_assessment': 'Adds one step only.',
            'change_control': cc.pk}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        new_url = f'{BASE}{r.data["id"]}/steps/'
        added = self.c().post(new_url, {'description': 'In-process hardness check', 'expected_range': '8-12', 'step_number': 3}, format='json')
        self.assertEqual(added.status_code, 201, added.content)
        # the approved original is unchanged
        self.assertEqual(self.mbr.steps.count(), 2)
        approved = self.c(self.qa).post(f'{BASE}{r.data["id"]}/transition/',
                                        {'action': 'approved', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(approved.status_code, 200, approved.content)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'approved')                 # approval alone replaces nothing
        head = User.objects.create_user(username='head', password='Secret123!', role='QA Head', site=self.site)
        final = self.c(head).post(f'{BASE}{r.data["id"]}/transition/',
                                  {'action': 'effective', 'esig_password': 'Secret123!'}, format='json')
        self.assertEqual(final.status_code, 200, final.content)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'superseded')
        self.assertEqual(self.c().post(new_url, {'description': 'late addition'}, format='json').status_code, 409)  # now locked
