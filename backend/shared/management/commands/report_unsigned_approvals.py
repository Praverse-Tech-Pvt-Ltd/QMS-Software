"""
Exception report: regulated records that sit in a status requiring an e-signature but have no
ESignature record.

READ-ONLY. It never creates, edits or "repairs" a signature or an approval (approved decisions #7:
do not fabricate signatures or silently repair approvals; QA assesses applicability, validity,
product impact and remediation). It only lists what exists so QA can assess it.

Evidence columns per record:
  esignature_record  - an ESignature row exists for this record (record_type = model name, record_id = pk)
  audit_entry        - an AuditLog entry shows the move into the current status (who / when)
Classification:
  SIGNED               esignature_record present
  AUDIT_ONLY           no ESignature row, but the audit trail shows who moved it there
                       (transition() verified the password at the time but did not store a signature record)
  NO_EVIDENCE          neither - highest priority for QA assessment

Usage:
  python manage.py report_unsigned_approvals
  python manage.py report_unsigned_approvals --app batch_records --csv report.csv
  python manage.py report_unsigned_approvals --only-exceptions
"""
import csv
import sys

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from core.models import AuditLog
from shared.models import ESignature

COLUMNS = ['app', 'model', 'record_id', 'label', 'status', 'is_active', 'site', 'classification',
           'esignature_record', 'audit_entry_user', 'audit_entry_time']


def _status_field(model):
    try:
        return model._meta.get_field('status')
    except Exception:
        return None


def signature_models(app_label=None):
    """Models that declare ESIG_REQUIRED_ACTIONS and have a status field."""
    found = []
    for model in apps.get_models():
        if app_label and model._meta.app_label != app_label:
            continue
        if getattr(model, 'ESIG_REQUIRED_ACTIONS', None) and _status_field(model) is not None:
            found.append(model)
    return found


def classify(model, obj):
    """Return a dict of report columns for one record."""
    has_esig = ESignature.objects.filter(record_type=model.__name__, record_id=str(obj.pk)).exists()
    ct = ContentType.objects.get_for_model(model)
    entry = (AuditLog.objects.filter(content_type=ct, object_id=str(obj.pk), changes__status__new=obj.status)
             .order_by('-timestamp').first())
    if has_esig:
        cls = 'SIGNED'
    elif entry:
        cls = 'AUDIT_ONLY'
    else:
        cls = 'NO_EVIDENCE'
    return {
        'app': model._meta.app_label,
        'model': model.__name__,
        'record_id': str(obj.pk),
        'label': str(obj)[:80],
        'status': obj.status,
        'is_active': getattr(obj, 'is_active', ''),
        'site': getattr(obj, 'site_id', '') or '',
        'classification': cls,
        'esignature_record': 'yes' if has_esig else 'no',
        'audit_entry_user': (entry.user_email or (entry.user_id or '')) if entry else '',
        'audit_entry_time': entry.timestamp.isoformat() if entry else '',
    }


def build_report(app_label=None):
    rows = []
    for model in signature_models(app_label):
        required = list(model.ESIG_REQUIRED_ACTIONS)
        for obj in model._base_manager.filter(status__in=required).order_by('pk'):
            rows.append(classify(model, obj))
    return rows


class Command(BaseCommand):
    help = 'Read-only exception report of records in an e-signature-required status with no ESignature record.'

    def add_arguments(self, parser):
        parser.add_argument('--app', help='Limit to one app label, e.g. batch_records')
        parser.add_argument('--csv', help='Write the report to this CSV file instead of the console table')
        parser.add_argument('--only-exceptions', action='store_true', help='Hide SIGNED records')

    def handle(self, *args, **opts):
        rows = build_report(opts.get('app'))
        if opts['only_exceptions']:
            rows = [r for r in rows if r['classification'] != 'SIGNED']

        if opts.get('csv'):
            with open(opts['csv'], 'w', newline='', encoding='utf-8') as fh:
                w = csv.DictWriter(fh, fieldnames=COLUMNS)
                w.writeheader()
                w.writerows(rows)
            self.stdout.write(f'Wrote {len(rows)} rows to {opts["csv"]}')
        else:
            for r in rows:
                self.stdout.write(
                    f'{r["classification"]:<12} {r["app"]}.{r["model"]} {r["record_id"]} '
                    f'status={r["status"]} esig_record={r["esignature_record"]} '
                    f'audit={r["audit_entry_user"] or "-"} {r["audit_entry_time"]}')

        counts = {}
        for r in rows:
            counts[r['classification']] = counts.get(r['classification'], 0) + 1
        self.stdout.write(f'Records in e-signature-required status: {len(rows)}  {counts}')
        self.stdout.write('No data was changed. QA must assess applicability, record validity, '
                          'product impact and remediation for each exception.')
        sys.stdout.flush()
