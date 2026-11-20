from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from accounts.models import Site
from batch_records.models import MasterBatchRecord
from core.models import AuditLog
from shared.models import ESignature
from shared.workflow import transition

User = get_user_model()


class TransitionStoresESignatureTests(TestCase):
    """Golden rule 4: a verified e-signature must leave a durable ESignature record."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(
            username='qa', password='Secret123!', role='QA', site=self.site, email='qa@example.com')
        self.mbr = MasterBatchRecord.objects.create(product='P', version='1', site=self.site, created_by=self.user)

    def test_signed_action_stores_esignature_linked_in_audit_log(self):
        transition(self.mbr, 'approved', self.user, 'looks right', 'Secret123!')
        sig = ESignature.objects.get()
        self.assertEqual((sig.user, sig.record_type, sig.record_id, sig.action),
                         (self.user, 'MasterBatchRecord', str(self.mbr.pk), 'approved'))
        self.assertIn('approved', sig.meaning)
        self.assertEqual(len(sig.password_hash), 64)
        log = AuditLog.objects.get(object_id=str(self.mbr.pk))
        self.assertEqual(log.changes['esignature_id'], sig.pk)
        self.assertEqual(log.changes['status'], {'old': 'draft', 'new': 'approved'})

    def test_password_is_never_stored_or_derived(self):
        transition(self.mbr, 'approved', self.user, '', 'Secret123!')
        import hashlib
        sig = ESignature.objects.get()
        self.assertNotEqual(sig.password_hash, hashlib.sha256(b'Secret123!').hexdigest())
        self.assertNotIn('Secret123!', sig.meaning)

    def test_wrong_or_missing_password_stores_nothing_and_keeps_status(self):
        for pw in ('', None, 'wrong'):
            with self.assertRaises(ValidationError):
                transition(self.mbr, 'approved', self.user, '', pw)
        self.mbr.refresh_from_db()
        self.assertEqual(self.mbr.status, 'draft')
        self.assertEqual(ESignature.objects.count(), 0)
        self.assertEqual(AuditLog.objects.filter(object_id=str(self.mbr.pk)).count(), 0)

    def test_action_without_esig_requirement_stores_no_signature(self):
        MasterBatchRecord.objects.filter(pk=self.mbr.pk).update(status='approved')
        self.mbr.refresh_from_db()
        # 'superseded' is not in ESIG_REQUIRED_ACTIONS for MBR
        transition(self.mbr, 'superseded', self.user, 'replaced')
        self.assertEqual(ESignature.objects.count(), 0)
        self.assertNotIn('esignature_id', AuditLog.objects.get(object_id=str(self.mbr.pk)).changes)

    def test_invalid_transition_stores_nothing(self):
        with self.assertRaises(ValidationError):
            transition(self.mbr, 'obsolete', self.user, '', 'Secret123!')  # draft -> obsolete not allowed
        self.assertEqual(ESignature.objects.count(), 0)
