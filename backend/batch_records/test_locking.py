from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from accounts.models import Site
from batch_records.models import MasterBatchRecord, MBRStep
from batch_records.tests import jwt_client
from shared.workflow import transition

User = get_user_model()


class ApprovedMBRLockTests(TestCase):
    """Approvals #5: approved (and obsolete) MBR content is locked; drafts stay editable."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.author = User.objects.create_user(username='prod', password='Secret123!', role='Production', site=self.site)
        self.qa = User.objects.create_user(username='qa', password='Secret123!', role='QA Manager', site=self.site)
        self.mbr = MasterBatchRecord.objects.create(
            product='Metformin', version='1', site=self.site, created_by=self.author, theoretical_yield='200.000',
            yield_formula='a/t*100', description='original')
        self.step = MBRStep.objects.create(mbr=self.mbr, step_number=1, description='step one')

    def approve(self):
        transition(self.mbr, 'approved', self.qa, 'ok', 'Secret123!')
        self.mbr.refresh_from_db()

    # --- API ---
    def test_draft_edit_works_and_sets_modified_by(self):
        r = jwt_client(self.author).patch(f'/api/v1/batch-records/mbr/{self.mbr.pk}/', {'description': 'edited'}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.mbr.refresh_from_db()
        self.assertEqual((self.mbr.description, self.mbr.modified_by), ('edited', self.author))

    def test_api_edit_of_approved_mbr_is_refused_with_409(self):
        self.approve()
        url = f'/api/v1/batch-records/mbr/{self.mbr.pk}/'
        for method, body in (('patch', {'description': 'sneaky'}), ('put', {'product': 'Metformin', 'version': '1', 'yield_formula': 'x'})):
            r = getattr(jwt_client(self.author), method)(url, body, format='json')
            self.assertEqual(r.status_code, 409, (method, r.content))
        self.mbr.refresh_from_db()
        self.assertEqual((self.mbr.description, self.mbr.yield_formula), ('original', 'a/t*100'))

    def test_obsolete_mbr_is_also_locked(self):
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='obsolete')   # legacy status, kept as it was
        r = jwt_client(self.author).patch(f'/api/v1/batch-records/mbr/{self.mbr.pk}/', {'description': 'x'}, format='json')
        self.assertEqual(r.status_code, 409)

    # --- model level (admin, shell, other code) ---
    def test_model_save_of_changed_content_refused_after_approval(self):
        self.approve()
        for field, value in (('product', 'Other'), ('version', '2'), ('theoretical_yield', '999'), ('yield_formula', 'x'),
                             ('description', 'x'), ('source_template', 'api_synthesis')):
            fresh = MasterBatchRecord.objects.get(pk=self.mbr.pk)
            setattr(fresh, field, value)
            with self.assertRaises(ValidationError, msg=field):
                fresh.save()

    def test_status_workflow_and_unchanged_content_still_save(self):
        self.approve()                                        # draft -> approved changed only status/modified_by
        self.assertEqual(self.mbr.status, 'approved')
        same = MasterBatchRecord.objects.get(pk=self.mbr.pk)
        same.save()                                           # nothing changed: fine
        same.theoretical_yield = 200                          # same value, different representation: fine
        same.save()
        head = User.objects.create_user(username='head', password='Secret123!', role='QA Head', site=self.site)
        transition(same, 'effective', head, 'final approval', 'Secret123!')   # approved -> effective still works
        same.refresh_from_db()
        self.assertEqual(same.status, 'effective')
        transition(same, 'superseded', head, 'replaced')
        same.refresh_from_db()
        self.assertEqual(same.status, 'superseded')

    def test_steps_locked_once_approved(self):
        self.step.description = 'edited while draft'
        self.step.save()                                       # draft: fine
        self.approve()
        with self.assertRaises(ValidationError):
            MBRStep.objects.create(mbr=self.mbr, step_number=2, description='new')
        step = MBRStep.objects.get(pk=self.step.pk)
        step.description = 'tamper'
        with self.assertRaises(ValidationError):
            step.save()
        with self.assertRaises(ValidationError):
            step.delete()
        self.assertEqual(MBRStep.objects.get(pk=self.step.pk).description, 'edited while draft')

    def test_draft_steps_can_still_be_deleted_and_added(self):
        MBRStep.objects.create(mbr=self.mbr, step_number=2, description='another')
        MBRStep.objects.get(step_number=2).delete()
        self.assertEqual(self.mbr.steps.count(), 1)

    def test_other_fields_like_inactive_flag_are_not_content(self):
        self.approve()
        fresh = MasterBatchRecord.objects.get(pk=self.mbr.pk)
        fresh.soft_delete(self.qa)                             # is_active / modified_by are not locked content
        fresh.refresh_from_db()
        self.assertFalse(fresh.is_active)
