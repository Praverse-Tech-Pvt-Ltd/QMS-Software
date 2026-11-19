import csv
import os
import tempfile
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import TestCase

from accounts.models import Site
from batch_records.models import MasterBatchRecord
from core.models import AuditLog
from shared.management.commands.report_unsigned_approvals import build_report
from shared.models import ESignature

User = get_user_model()


class UnsignedApprovalsReportTests(TestCase):
    """Approvals #7: identify approvals with no signature record; never fabricate or repair anything."""

    def setUp(self):
        self.site = Site.objects.create(name='Mumbai Plant', code='MUM')
        self.user = User.objects.create_user(
            username='qa', password='Secret123!', role='QA', site=self.site, email='qa@example.com')

    def mbr(self, version, status='draft'):
        return MasterBatchRecord.objects.create(
            product='P', version=version, site=self.site, created_by=self.user, status=status)

    def rows(self, **kw):
        return {r['record_id']: r for r in build_report('batch_records', **kw) if r['model'] == 'MasterBatchRecord'}

    def test_classification(self):
        # legacy shape: approval left an audit entry but no ESignature row (what transition() did before)
        via_transition = self.mbr('1', status='approved')
        AuditLog.objects.create(
            user=self.user, user_email=self.user.email, action='APPROVE',
            content_type=ContentType.objects.get_for_model(MasterBatchRecord), object_id=str(via_transition.pk),
            changes={'status': {'old': 'draft', 'new': 'approved'}})
        silent = self.mbr('2', status='approved')           # status set with no trail at all
        signed = self.mbr('3', status='approved')
        ESignature.objects.create(user=self.user, password_hash='x', record_type='MasterBatchRecord',
                                  record_id=str(signed.pk), action='approved')
        draft = self.mbr('4')                                # not in a signature-required status

        rows = self.rows()
        self.assertEqual(rows[str(via_transition.pk)]['classification'], 'AUDIT_ONLY')
        self.assertEqual(rows[str(via_transition.pk)]['audit_entry_user'], 'qa@example.com')
        self.assertEqual(rows[str(silent.pk)]['classification'], 'NO_EVIDENCE')
        self.assertEqual(rows[str(signed.pk)]['classification'], 'SIGNED')
        self.assertNotIn(str(draft.pk), rows)

    def test_soft_deleted_records_are_still_reported(self):
        gone = self.mbr('9', status='approved')
        MasterBatchRecord.objects.filter(pk=gone.pk).update(is_active=False)
        self.assertIn(str(gone.pk), self.rows())

    def test_command_is_read_only(self):
        self.mbr('1', status='approved')
        before = (ESignature.objects.count(), AuditLog.objects.count(), MasterBatchRecord.objects.filter(status='approved').count())
        out = StringIO()
        call_command('report_unsigned_approvals', '--app', 'batch_records', stdout=out)
        after = (ESignature.objects.count(), AuditLog.objects.count(), MasterBatchRecord.objects.filter(status='approved').count())
        self.assertEqual(before, after)
        self.assertIn('NO_EVIDENCE', out.getvalue())
        self.assertIn('No data was changed', out.getvalue())

    def test_csv_output_and_only_exceptions_filter(self):
        signed = self.mbr('1', status='approved')
        ESignature.objects.create(user=self.user, password_hash='x', record_type='MasterBatchRecord',
                                  record_id=str(signed.pk), action='approved')
        self.mbr('2', status='approved')
        path = os.path.join(tempfile.mkdtemp(), 'r.csv')
        call_command('report_unsigned_approvals', '--app', 'batch_records', '--only-exceptions', '--csv', path, stdout=StringIO())
        with open(path, encoding='utf-8') as fh:
            data = list(csv.DictReader(fh))
        self.assertEqual([r['classification'] for r in data], ['NO_EVIDENCE'])
