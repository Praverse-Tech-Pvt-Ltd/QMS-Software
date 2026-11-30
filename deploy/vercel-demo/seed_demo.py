"""
Demo seed for the NexGen QMS review deployment.

Creates ONE fictional plant ("Demo Pharma Ltd.", Vadodara), nine fictional users and a realistic spread
of records in every module, through the real Django models (so IDs, history and validation behave as
they do in the real product). Everything here is invented. Nothing is real company data.

Run from the backend folder:
    DATABASE_URL=sqlite:///path/to/demo.sqlite3  DEMO_PASSWORD=...  python ../deploy/vercel-demo/seed_demo.py

Idempotent: wipes nothing, but refuses to run twice (checks for the demo site).
"""
import datetime as dt
import os
import sys

BACKEND = os.environ.get('QMS_BACKEND_DIR') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'backend')
sys.path.insert(0, os.path.abspath(BACKEND))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402

django.setup()

from decimal import Decimal  # noqa: E402

from django.core.files.base import ContentFile  # noqa: E402
from django.utils import timezone  # noqa: E402

from accounts.models import Site, User  # noqa: E402
from aigov.models import AiOutputRecord, AiReview  # noqa: E402
from audits.models import Audit, AuditResponse, Finding  # noqa: E402
from batch_records.models import (  # noqa: E402
    BatchProductionRecord, BatchRelease, BPRStep, ExcursionRiskCriterion, IPQCCheck, MasterBatchRecord, MBRStep,
)
from complaints.models import Complaint, Investigation  # noqa: E402
from dms.models import Document, DocumentVersion  # noqa: E402
from docstudio.models import RegulatoryAssessment  # noqa: E402
from environmental.models import EMResult, EMSamplingPlan  # noqa: E402
from knowledge.models import FDA483Observation, SOPChunk  # noqa: E402
from laboratory.models import (  # noqa: E402
    CalibrationRecord, COATemplate, Instrument, Sample, Specification, TestRequest, TestResult,
)
from logbooks.models import Logbook, LogbookEntry  # noqa: E402
from nonconformance.models import Disposition, HoldRecord, NCReport  # noqa: E402
from quality.models import (  # noqa: E402
    Capa, CapaAction, CCFTemplate, ChangeControl, Deviation, EffectivenessCheck, OOSInvestigation, OOSPhase1,
)
from recall.models import RecallRecord  # noqa: E402
from risk.models import Mitigation, Risk, ResidualRisk  # noqa: E402
from shared.models import ActionItem, ESignature  # noqa: E402
from stability.models import StabilityProtocol, StabilityPullPoint  # noqa: E402
from suppliers.models import ASLEntry, Scorecard, Supplier  # noqa: E402
from training.models import TrainingAssignment, TrainingPlan  # noqa: E402

PASSWORD = os.environ.get('DEMO_PASSWORD')
if not PASSWORD:
    sys.exit('Set DEMO_PASSWORD (the shared demo-user password) before running.')

if Site.objects.filter(code='VAD1').exists():
    sys.exit('Demo data already present. Delete the database file and migrate again to re-seed.')

TODAY = dt.date.today()
NOW = timezone.now()


def d(days):
    """A date `days` from today (negative = in the past)."""
    return TODAY + dt.timedelta(days=days)


def ago(obj, days):
    """Back-date created_at/updated_at so dashboards and trends have a believable history."""
    ts = NOW - dt.timedelta(days=days)
    type(obj).objects.filter(pk=obj.pk).update(created_at=ts, updated_at=ts)
    return obj


# ---------------------------------------------------------------- site and people
site = Site.objects.create(name='Demo Pharma Ltd. — Vadodara OSD & API', code='VAD1', country='India')

PEOPLE = [
    # username, first, last, role, department, employee_id, superuser
    ('rajesh', 'Rajesh', 'Kapoor', 'Admin', 'Management', 'DP0001', True),
    ('anita', 'Anita', 'Rao', 'QA Head', 'Quality Assurance', 'DP0002', False),
    ('meera', 'Meera', 'Shah', 'QA Manager', 'Quality Assurance', 'DP0003', False),
    ('priya', 'Priya', 'Nair', 'QA Executive', 'Quality Assurance', 'DP0004', False),
    ('rohan', 'Rohan', 'Mehta', 'QC', 'Quality Control', 'DP0005', False),
    ('vikram', 'Vikram', 'Desai', 'Production', 'Production', 'DP0006', False),
    ('sneha', 'Sneha', 'Iyer', 'Regulatory Affairs', 'Regulatory Affairs', 'DP0007', False),
    ('kiran', 'Kiran', 'Patel', 'Warehouse', 'Warehouse', 'DP0008', False),
    ('viewer', 'Guest', 'Reviewer', 'Viewer', 'Quality Assurance', 'DP0009', False),
]
U = {}
for username, first, last, role, dept, emp, sup in PEOPLE:
    u = User(username=username, first_name=first, last_name=last, email=f'{username}@demo-pharma.example',
             role=role, department=dept, employee_id=emp, site=site, is_staff=sup, is_superuser=sup)
    u.set_password(PASSWORD)
    u.save()
    U[username] = u


def esig(user, record_type, record_id, action, meaning=''):
    """A real e-signature row (password is stored hashed, as the product does)."""
    return ESignature.objects.create(
        user=user, password_hash=user.password, record_type=record_type, record_id=str(record_id),
        action=action, meaning=meaning or f'{action} by {user.get_full_name()}')


def base(**kw):
    """Common BaseModel fields."""
    kw.setdefault('site', site)
    return kw


# ---------------------------------------------------------------- document control (DMS)
DOCS = [
    ('Deviation Management', 'SOP', 'Quality Assurance', 'EFFECTIVE', 'anita'),
    ('CAPA Management', 'SOP', 'Quality Assurance', 'EFFECTIVE', 'anita'),
    ('Change Control', 'SOP', 'Quality Assurance', 'EFFECTIVE', 'meera'),
    ('Handling of Out-of-Specification (OOS) Results', 'SOP', 'Quality Control', 'EFFECTIVE', 'rohan'),
    ('Equipment Cleaning and Line Clearance in Tablet Compression', 'SOP', 'Production', 'EFFECTIVE', 'vikram'),
    ('Calibration of Analytical Balances', 'SOP', 'Quality Control', 'EFFECTIVE', 'rohan'),
    ('Environmental Monitoring of Classified Areas', 'SOP', 'Quality Assurance', 'REVIEW', 'priya'),
    ('Vendor Qualification and Approved Supplier List', 'SOP', 'Quality Assurance', 'APPROVED', 'meera'),
    ('Good Documentation Practices', 'POL', 'Quality Assurance', 'EFFECTIVE', 'anita'),
    ('Data Integrity Policy', 'POL', 'Quality Assurance', 'EFFECTIVE', 'anita'),
    ('Sampling of Raw Materials (Work Instruction)', 'WI', 'Warehouse', 'EFFECTIVE', 'kiran'),
    ('Batch Record Review Checklist', 'FORM', 'Quality Assurance', 'DRAFT', 'priya'),
    ('Stability Study Protocol — Template', 'FORM', 'Quality Control', 'DRAFT', 'rohan'),
    ('Gowning Procedure for Grade C Areas', 'SOP', 'Production', 'OBSOLETE', 'vikram'),
]
SOP_TEXT = {
    'Deviation Management': (
        '1. Purpose\nTo define how deviations from approved procedures or specifications are raised, '
        'investigated and closed.\n\n5.2 Initial assessment\nThe originator reports the deviation to QA within '
        'one working day. QA assigns a classification (Minor, Major, Critical) using the risk matrix.\n\n5.4 '
        'Investigation\nRoot cause is established using a documented tool (5-Why, fishbone). A deviation is not '
        'closed until each CAPA raised from it is complete or has an approved due date.'),
    'Handling of Out-of-Specification (OOS) Results': (
        '5.1 Phase 1 laboratory investigation\nThe analyst informs the supervisor immediately. The laboratory '
        'checks instrument performance, calculations, standards and sample preparation. No retest is performed '
        'until the Phase 1 checklist is complete.\n\n5.3 Phase 2 full-scale investigation\nIf no assignable cause '
        'is found, QA leads a production and laboratory investigation, including review of the manufacturing '
        'record. Resampling is allowed only with QA approval.'),
    'Change Control': (
        '5.1 Initiation\nAny change to a validated process, equipment, material, specification or document '
        'is raised as a change control before implementation.\n\n5.3 Impact assessment\nQA, Production, QC and '
        'Regulatory Affairs assess impact. Regulatory Affairs confirms whether a variation or notification is '
        'required before approval.'),
    'Equipment Cleaning and Line Clearance in Tablet Compression': (
        '6.2 Line clearance\nBefore starting a new batch, remove all material and documents of the previous '
        'batch. QA verifies the line and signs the clearance checklist.\n\n6.4 Cleaning verification\nVisual '
        'inspection and swab sampling are performed as per the cleaning validation protocol.'),
}
doc_objs = {}
for i, (title, typ, dept, status, owner) in enumerate(DOCS):
    doc = Document.objects.create(title=title, doc_type=typ, status=status, owner=U[owner], department=dept,
                                  review_frequency_months=24)
    body = SOP_TEXT.get(title, f'{title}\n\nThis is a demonstration document for a fictional company.')
    DocumentVersion.objects.create(
        document=doc, version_number='1.0', created_by=U[owner],
        change_log='Initial release' if status != 'OBSOLETE' else 'Superseded by Production SOP-PRD-2026-004',
        file=ContentFile(body.encode('utf-8'), name=f'{doc.document_id}_v1.0.txt'))
    if status == 'EFFECTIVE' and i % 3 == 0:
        # a few documents are close to their periodic review so that the "review due" view has content
        Document.objects.filter(pk=doc.pk).update(next_review_date=d(12 + i * 3), last_review_date=d(-700))
    ago(doc, 300 - i * 12)
    doc_objs[title] = doc
Document.objects.filter(pk=doc_objs['CAPA Management'].pk).update(next_review_date=d(-9))  # overdue review

# ---------------------------------------------------------------- deviations → CAPA → change control
DEVS = [
    ('Temperature excursion in Granulation Room 2', 'During the 02:00 shift the room temperature log read 29.4 °C '
     'against a limit of 25 °C for about 40 minutes (HVAC fan belt slipped).', 'Product on hold; HVAC restarted; '
     'room cleared.', 'Worn drive belt not on preventive-maintenance schedule.', 'MAJOR', 'CAPA_REQUIRED',
     'Production', -26, 'vikram'),
    ('Weighing balance failed daily verification (Dispensing)', 'Balance WB-014 failed the 10 g check weight '
     '(read 10.06 g, limit ±0.02 g) before dispensing of Metformin batch.', 'Balance tagged out of service; '
     'material re-weighed on WB-011.', '', 'MINOR', 'INVESTIGATION', 'Warehouse', -4, 'kiran'),
    ('Tablet hardness out of trend — Amlodipine 5 mg', 'In-process hardness averaged 4.1 kP against a target of '
     '6–9 kP over three consecutive samples at compression.', 'Compression speed reduced; batch quarantined '
     'pending review.', 'Punch wear and low compression force suspected.', 'MAJOR', 'QA_REVIEW', 'Production',
     -11, 'vikram'),
    ('Missing second-person verification on a batch record page', 'Page 7 of the BMR for Pantoprazole 40 mg had '
     'no checked-by signature for the lubrication step.', 'Page identified at QA review; operator and '
     'supervisor interviewed.', 'Step signature block not highlighted in the template.', 'MINOR', 'UNDER_REVIEW',
     'Quality Assurance', -7, 'priya'),
    ('Sterile-filter integrity test not documented (API block)', 'The integrity test result for filter F-208 '
     'was verbally reported but not recorded in the logbook.', 'Test repeated and recorded; filter passed.',
     'Logbook entry skipped during shift handover.', 'MAJOR', 'APPROVED', 'Production', -34, 'vikram'),
    ('Reference standard used after expiry', 'Working standard WS-0442 was used in HPLC assay for one run, three '
     'days past its assigned expiry date.', 'Results quarantined; run repeated with a valid standard.',
     'Expiry check missing from the weighing checklist.', 'MAJOR', 'CLOSED', 'Quality Control', -58, 'rohan'),
    ('Pest-control logbook not signed for two weeks', 'The pest-control contractor visited but the logbook was not '
     'countersigned by the Warehouse for 14 days.', '', '', 'MINOR', 'DRAFT', 'Warehouse', -1, 'kiran'),
    ('Unexpected peak in HPLC chromatogram — Atorvastatin assay', 'An unidentified peak at RRT 1.32 appeared in '
     'three sample injections but not in the standard.', 'Column flushed; sequence stopped; QC head informed.',
     '', 'CRITICAL', 'INVESTIGATION', 'Quality Control', -2, 'rohan'),
]
dev_objs = []
for title, desc, imm, rc, risk, status, dept, days, who in DEVS:
    dev = Deviation.objects.create(
        title=title, description=desc, immediate_actions=imm, root_cause=rc, risk_level=risk, status=status,
        raised_by=U[who], department=dept, occurrence_date=d(days))
    ago(dev, abs(days))
    dev_objs.append(dev)

CAPAS = [
    ('Add drive belts to the preventive-maintenance plan and fit a room temperature alarm', 'Quality Assurance',
     'CORRECTIVE', 'IMPLEMENTATION', 'vikram', 18, dev_objs[0], 'Belt replacement is overdue; no alarm on the room '
     'temperature loop.', 'Replace belts quarterly, add alarm with SMS to shift supervisor, retrain engineering.'),
    ('Highlight second-person verification blocks in all BMR templates', 'Quality Assurance', 'PREVENTIVE',
     'PLANNING', 'priya', 32, dev_objs[3], 'Template layout allows the signature block to be missed.',
     'Redesign BMR template; add a QA line-by-line check at issuance.'),
    ('Add reference-standard expiry check to the weighing checklist', 'Quality Control', 'CORRECTIVE',
     'EFFECTIVENESS_PENDING', 'rohan', -10, dev_objs[5], 'Expiry check not part of the analyst checklist.',
     'Update checklist and SOP; train all analysts.'),
    ('Logbook countersign reminder for contractor visits', 'Warehouse', 'PREVENTIVE', 'PENDING', 'anita', 21,
     None, 'No owner for countersigning external contractor entries.', 'Assign owner and add weekly review.'),
    ('Re-qualify sterile filter integrity test procedure', 'Production', 'CORRECTIVE', 'VERIFIED', 'vikram', -40,
     dev_objs[4], 'Procedure did not require a logbook entry before releasing the filter.',
     'Revise SOP and add a QA witness step.'),
    ('Punch inspection and replacement schedule for compression tooling', 'Production', 'CORRECTIVE',
     'IMPLEMENTATION', 'vikram', 9, dev_objs[2], 'Punch wear measurement not part of the routine.',
     'Introduce monthly punch gauge and wear limit.'),
]
capa_objs = []
for title, dept, typ, status, who, due, dev, rc, plan in CAPAS:
    c = Capa.objects.create(title=title, description=title, department=dept, action_type=typ, status=status,
                            assigned_to=U[who], due_date=d(due), deviation=dev, root_cause=rc, action_plan=plan)
    ago(c, 30 + len(capa_objs) * 5)
    capa_objs.append(c)

for c, rows in [
    (capa_objs[0], [('Replace drive belts on AHU-4 and AHU-5', 'Engineering', 6, 'DONE'),
                    ('Install temperature alarm with SMS escalation', 'Engineering', 14, 'IN_PROGRESS'),
                    ('Update PM schedule and train engineering team', 'QA', 18, 'PENDING')]),
    (capa_objs[1], [('Redesign BMR template with highlighted sign blocks', 'QA', 20, 'IN_PROGRESS'),
                    ('QA line-by-line check at issuance for first 10 batches', 'QA', 32, 'PENDING')]),
    (capa_objs[2], [('Revise weighing checklist and SOP-QC-014', 'QC', -20, 'DONE'),
                    ('Train all analysts and record', 'QC', -12, 'DONE')]),
    (capa_objs[5], [('Procure punch wear gauge', 'Production', 3, 'DONE'),
                    ('Introduce monthly punch inspection log', 'Production', 9, 'IN_PROGRESS')]),
]:
    for desc, owner, due, status in rows:
        CapaAction.objects.create(capa=c, description=desc, owner=owner, due_date=d(due), status=status)

EffectivenessCheck.objects.create(capa=capa_objs[2], criteria='No expired standard used in 60 days of analytical '
                                  'runs; 100 % checklist compliance in QA spot-check.', due_date=d(35),
                                  result='pending')
EffectivenessCheck.objects.create(capa=capa_objs[4], criteria='Two consecutive sterile-filter tests with logbook '
                                  'entry before release.', due_date=d(-15), result='pass', reviewed_by=U['anita'],
                                  reviewed_at=NOW - dt.timedelta(days=14))

# change-control templates + change controls
CCFTemplate.objects.create(
    created_by=U['meera'], site=site, change_category='PERMANENT', name='Permanent change — standard form',
    is_default=True, template_fields={
        'Change summary': '{title}',
        'Reason for change': '{justification}',
        'Departments affected': '{department}',
        'Regulatory impact': 'To be assessed by Regulatory Affairs before approval.',
        'Validation impact': 'To be confirmed by QA ({cc_id}).',
    })
CHANGES = [
    ('Switch API supplier for Metformin HCl to a second qualified source',
     'Qualify Everest Chemicals as a second source to remove single-supplier risk.',
     'Supply continuity: current vendor lead time has doubled.', 'PERMANENT', 'EVALUATION', 'Quality Assurance',
     35, 'meera', {'areas': {'Production': True, 'Quality Control': True, 'Regulatory Affairs': True,
                              'Warehouse': False, 'Engineering': False},
                   'risk_level': 'High', 'risk_notes': 'New API source needs a bridging batch and a variation '
                   'filing in regulated markets.', 'mitigation': 'Three validation batches and stability '
                   'commitment; RA to confirm filing category.'}, 'High'),
    ('Replace tablet press punches with a new tooling set',
     'Replace worn B-tooling punches on Press 2 (CAPA linked).', 'Prevents hardness variability seen in '
     'DEV-Amlodipine investigation.', 'STANDARD', 'IMPLEMENTATION', 'Production', 14, 'vikram',
     {'areas': {'Production': True, 'Quality Control': False, 'Engineering': True},
      'risk_level': 'Medium', 'risk_notes': 'Tooling change on a validated process.',
      'mitigation': 'Run three confirmation batches with enhanced IPQC.'}, 'Medium'),
    ('Extend hold time of purified water loop sampling to 48 h',
     'Allow sampling at 48 h in place of 24 h for non-critical points.', 'Reduce sampling load without '
     'affecting quality trending.', 'TEMPORARY', 'APPROVAL', 'Quality Control', 20, 'rohan',
     {'areas': {'Quality Control': True, 'Engineering': True}, 'risk_level': 'Low', 'risk_notes': '',
      'mitigation': 'Trend review monthly.'}, 'Low'),
    ('Update BMR template with highlighted verification blocks', 'Template change from CAPA action.',
     'Closes the second-person verification gap.', 'STANDARD', 'DRAFT', 'Quality Assurance', 45, 'priya', {},
     'Low'),
    ('Move stability chamber 3 to the new warehouse annex', 'Relocation of a qualified chamber.',
     'Create room for the new packaging line.', 'PERMANENT', 'CLOSED', 'Quality Control', -20, 'rohan',
     {'areas': {'Quality Control': True, 'Engineering': True}, 'risk_level': 'Medium', 'risk_notes': 'Requalification '
      'required after the move.', 'mitigation': 'Full IQ/OQ/PQ done; mapping study passed.'}, 'Medium'),
]
change_objs = []
tmpl = CCFTemplate.objects.get(change_category='PERMANENT')
for title, desc, just, typ, status, dept, tgt, who, impact, risk in CHANGES:
    cc = ChangeControl.objects.create(
        title=title, description=desc, justification=just, change_type=typ, status=status, department=dept,
        target_date=d(tgt), initiator=U[who], impact_data=impact, risk_level=risk,
        capa=capa_objs[5] if 'punch' in title.lower() else None)
    if typ == 'PERMANENT':
        ChangeControl.objects.filter(pk=cc.pk).update(filled_ccf=tmpl.render(cc))
    ago(cc, 25 - len(change_objs) * 3)
    change_objs.append(cc)

# ---------------------------------------------------------------- laboratory + OOS
INSTR = [
    ('HPLC-01', 'HPLC Agilent 1260 Infinity II', 'Agilent', 'QC Lab 1', 365, -300, 65, 'active'),
    ('HPLC-02', 'HPLC Waters Alliance e2695', 'Waters', 'QC Lab 1', 365, -350, 15, 'due'),
    ('WB-011', 'Analytical balance XPE205', 'Mettler Toledo', 'Dispensing', 180, -100, 80, 'active'),
    ('WB-014', 'Analytical balance MS304TS', 'Mettler Toledo', 'Dispensing', 180, -190, -10, 'overdue'),
    ('UV-03', 'UV-Vis spectrophotometer UV-1900i', 'Shimadzu', 'QC Lab 2', 365, -120, 245, 'active'),
    ('DT-02', 'Dissolution tester 8-station', 'Electrolab', 'QC Lab 2', 180, -170, 10, 'due'),
]
inst_objs = {}
for iid, name, model, loc, freq, last, nxt, status in INSTR:
    inst = Instrument.objects.create(
        created_by=U['rohan'], site=site, instrument_id=iid, name=name, model=model, manufacturer=model,
        location=loc, department='Quality Control', calibration_frequency_days=freq,
        last_calibration_date=d(last), next_calibration_date=d(nxt), status=status)
    inst_objs[iid] = inst
    if status in ('active', 'due'):
        sig = esig(U['rohan'], 'Instrument', inst.pk, 'calibration')
        CalibrationRecord.objects.create(
            created_by=U['rohan'], site=site, instrument=inst, calibration_date=d(last), performed_by=U['rohan'],
            calibration_type='external', result='pass', certificate_number=f'CAL-{iid}-{abs(last)}',
            next_due_date=d(nxt), esignature=sig)

SPECS = [
    ('Metformin HCl Tablets IP 500 mg', 'Assay', 'HPLC', 95.0, 105.0, '% LC'),
    ('Metformin HCl Tablets IP 500 mg', 'Dissolution (Q)', 'Apparatus 2, 50 rpm', 80.0, 120.0, '% LC'),
    ('Amlodipine Besylate Tablets 5 mg', 'Assay', 'HPLC', 90.0, 110.0, '% LC'),
    ('Amlodipine Besylate Tablets 5 mg', 'Hardness', 'Hardness tester', 6.0, 9.0, 'kP'),
    ('Atorvastatin Calcium Tablets 10 mg', 'Assay', 'HPLC', 90.0, 110.0, '% LC'),
    ('Pantoprazole GR Tablets 40 mg', 'Assay', 'HPLC', 95.0, 105.0, '% LC'),
]
for prod, test, method, lo, hi, unit in SPECS:
    Specification.objects.create(created_by=U['rohan'], site=site, product=prod, test_name=test, method=method,
                                 lower_limit=Decimal(str(lo)), upper_limit=Decimal(str(hi)), unit=unit)
COATemplate.objects.create(
    created_by=U['rohan'], site=site, product='Metformin HCl Tablets IP 500 mg', template_name='Finished product COA',
    header_text='Demo Pharma Ltd., Vadodara — Certificate of Analysis', footer_text='Computer-generated, valid without signature.',
    test_sections=[{'name': 'Description'}, {'name': 'Assay'}, {'name': 'Dissolution'}])

SAMPLES = [
    ('Metformin HCl Tablets IP 500 mg', 'MET-2611-04', 'finished', 'completed', -9, [('Assay', 99.4, 'completed', -8),
        ('Dissolution (Q)', 94.2, 'completed', -8)]),
    ('Amlodipine Besylate Tablets 5 mg', 'AML-2611-02', 'in_process', 'testing', -3,
        [('Assay', None, 'in_progress', 2), ('Hardness', 4.1, 'completed', -2)]),
    ('Atorvastatin Calcium Tablets 10 mg', 'ATO-2611-01', 'finished', 'testing', -2,
        [('Assay', 86.7, 'completed', -1)]),
    ('Pantoprazole GR Tablets 40 mg', 'PAN-2611-03', 'finished', 'released', -15,
        [('Assay', 100.2, 'completed', -14)]),
    ('Starch (excipient)', 'EXC-2611-11', 'raw_material', 'received', -1, [('Identification', None, 'pending', 3)]),
]
sample_objs = []
oos_test_result = None
for prod, lot, stype, status, days, tests in SAMPLES:
    s = Sample.objects.create(created_by=U['rohan'], site=site, product=prod, batch_lot=lot, sample_type=stype,
                              received_date=d(days), received_by=U['kiran'], status=status)
    sample_objs.append(s)
    for test, value, tstatus, due in tests:
        tr = TestRequest.objects.create(created_by=U['rohan'], site=site, sample=s, test_name=test, method='HPLC',
                                        assigned_analyst=U['rohan'], due_date=d(due), status=tstatus)
        if value is not None:
            spec = Specification.objects.filter(product=prod, test_name=test).first()
            res = TestResult.objects.create(
                created_by=U['rohan'], site=site, test_request=tr, result_value=Decimal(str(value)),
                unit=spec.unit if spec else '% LC',
                specification_lower=spec.lower_limit if spec else None,
                specification_upper=spec.upper_limit if spec else None, entered_by=U['rohan'],
                reviewed_by=U['meera'] if tstatus == 'completed' else None)
            if lot == 'ATO-2611-01':
                oos_test_result = res

oos = OOSInvestigation.objects.create(
    product='Atorvastatin Calcium Tablets 10 mg', batch_lot='ATO-2611-01', test_name='Assay', specification='90.0–110.0 % LC',
    result_obtained='86.7 % LC', phase='phase1', created_by=U['rohan'], linked_test_result=oos_test_result)
OOSPhase1.objects.create(investigation=oos, instrument_check=True, analyst_retest_result='Pending QA approval',
                         calculation_error_found=False,
                         additional_notes='Instrument suitability passed; standard and sample preparation under review.')
oos2 = OOSInvestigation.objects.create(
    product='Metformin HCl Tablets IP 500 mg', batch_lot='MET-2610-09', test_name='Dissolution (Q)',
    specification='NLT 80 % at 45 min', result_obtained='77.8 % (one vessel)', phase='invalidated',
    assignable_cause=True, invalidation_reason='Air bubble on basket confirmed by video; retest within limits.',
    created_by=U['rohan'], linked_capa=capa_objs[2])

# ---------------------------------------------------------------- non-conformance, recall, complaints
NC = [
    ('Metformin HCl Tablets IP 500 mg', 'MET-2610-07', 120, 'kg', 'Tablet capping observed in 0.8 % of the '
     'blister pack sample.', 'Physical defect', 'major', True, 'open', None),
    ('Amlodipine Besylate Tablets 5 mg', 'AML-2611-02', 85, 'kg', 'Hardness below limit at compression.',
     'Process', 'major', True, 'dispositioned', 'rework'),
    ('Aluminium foil (packaging)', 'PK-2611-33', 400, 'rolls', 'Foil printing smudged on three rolls.',
     'Packaging material', 'minor', False, 'closed', 'rtv'),
    ('Pantoprazole GR Tablets 40 mg', 'PAN-2610-02', 30, 'kg', 'Coating colour variation (visual).',
     'Appearance', 'minor', False, 'open', None),
]
nc_objs = []
for prod, lot, qty, unit, desc, cat, sev, hold, status, decision in NC:
    nc = NCReport.objects.create(created_by=U['priya'], site=site, product=prod, batch_lot=lot,
                                 quantity_affected=Decimal(qty), unit=unit, defect_description=desc,
                                 defect_category=cat, severity=sev, hold_status=hold, status=status)
    nc_objs.append(nc)
    if hold:
        HoldRecord.objects.create(nc=nc, placed_by=U['meera'], reason='Material on QA hold pending investigation.',
                                  released_by=U['meera'] if status != 'open' else None,
                                  released_at=NOW if status != 'open' else None)
    if decision:
        disp = Disposition.objects.create(created_by=U['anita'], site=site, nc=nc, decision=decision,
                                          decided_by=U['anita'], esignature=esig(U['anita'], 'NCReport', nc.pk, 'disposition'),
                                          justification='Decision recorded with QA Head e-signature after review.')
        nc.disposition = disp
        nc.save(update_fields=['disposition'])

CMP = [
    ('customer', 'Metformin HCl Tablets IP 500 mg', 'MET-2609-05', 'Pharmacy reported crushed tablets in a '
     'blister strip.', 'major', False, 'in_investigation', -12),
    ('hcp', 'Amlodipine Besylate Tablets 5 mg', 'AML-2609-01', 'Physician reports dizziness after switch of '
     'brand; asks if composition changed.', 'major', True, 'in_investigation', -6),
    ('distributor', 'Pantoprazole GR Tablets 40 mg', 'PAN-2608-07', 'Cartons arrived with damaged corners.',
     'minor', False, 'pending_closure', -25),
    ('customer', 'Atorvastatin Calcium Tablets 10 mg', 'ATO-2608-02', 'Customer asked about expiry date '
     'legibility.', 'minor', False, 'closed', -50),
    ('regulator', 'Metformin HCl Tablets IP 500 mg', 'MET-2606-01', 'State FDA query on stability data.',
     'major', False, 'new', -2),
]
cmp_objs = []
for ctype, prod, lot, desc, sev, rep, status, days in CMP:
    c = Complaint.objects.create(created_by=U['priya'], site=site, complainant_type=ctype, product=prod,
                                 batch_lot=lot, description=desc, severity=sev, regulatory_reportable=rep,
                                 status=status, received_date=d(days), response_deadline=d(days + 30))
    ago(c, abs(days))
    cmp_objs.append(c)
Investigation.objects.create(created_by=U['meera'], site=site, complaint=cmp_objs[0], investigator=U['meera'],
                             findings='Retained samples reviewed; capping tendency noted in the same lot.',
                             root_cause='Compression force at lower end of range.', conclusion='')
Investigation.objects.create(created_by=U['meera'], site=site, complaint=cmp_objs[3], investigator=U['meera'],
                             findings='Expiry print legible in retained samples; isolated printer fault.',
                             root_cause='Inkjet nozzle blockage.', conclusion='No product impact. Closed.',
                             completed_date=d(-45))
Complaint.objects.filter(pk=cmp_objs[0].pk).update(linked_nc=nc_objs[0])

RecallRecord.objects.create(created_by=U['anita'], site=site, product='Metformin HCl Tablets IP 500 mg',
                            batch_lots=['MET-2610-07'], recall_class='II',
                            reason='Capping defect in distributed batch; precautionary recall to retailer level.',
                            initiated_date=d(-5), regulatory_notified=True, notification_date=d(-4), status='active',
                            linked_complaint=cmp_objs[0], linked_nc=nc_objs[0])

# ---------------------------------------------------------------- audits and findings
AUD = [
    ('internal', 'Production — tablet compression and coating', 'Production', 'in_progress', -3, None),
    ('external', 'Customer audit by a EU distributor (GMP)', 'Quality Assurance', 'planned', 38, None),
    ('supplier', 'Qualification audit of Everest Chemicals (API)', 'Quality Assurance', 'planned', 18, None),
    ('internal', 'Quality Control laboratory data integrity', 'Quality Control', 'completed', -40, -38),
]
aud_objs = []
for typ, scope, dept, status, sched, actual in AUD:
    a = Audit.objects.create(created_by=U['anita'], site=site, type=typ, scope=scope, lead_auditor=U['meera'],
                             auditee_department=dept, status=status, scheduled_date=d(sched),
                             actual_date=d(actual) if actual else None,
                             criteria=['21 CFR 211', 'EU GMP Annex 11', 'Company SOPs'])
    aud_objs.append(a)
F = [
    (aud_objs[3], 'major', 'Shared login used on HPLC-02 workstation by two analysts.', '21 CFR 211.68', -20,
     'response_pending'),
    (aud_objs[3], 'minor', 'Audit trail review not recorded for two weeks in March.', 'Annex 11 §9', -10, 'open'),
    (aud_objs[3], 'observation', 'Sample log storage cabinet unlocked during lunch.', 'Company SOP QC-009', 30,
     'open'),
    (aud_objs[0], 'minor', 'Line clearance checklist not countersigned by QA for one batch.', '21 CFR 211.130',
     14, 'open'),
]
fin_objs = []
for aud, sev, desc, clause, due, status in F:
    fin_objs.append(Finding.objects.create(created_by=U['meera'], site=site, audit=aud, severity=sev,
                                           description=desc, reference_clause=clause, due_date=d(due),
                                           status=status, capa=capa_objs[1] if sev == 'major' else None))
AuditResponse.objects.create(created_by=U['rohan'], site=site, finding=fin_objs[0], responder=U['rohan'],
                             response_text='Individual accounts created; shared account disabled on 12 Nov.',
                             accepted_by_lead=False)

# ---------------------------------------------------------------- training
PLANS = [
    ('Data Integrity — ALCOA+ for Laboratory Staff', 'Quality Control', 'Anita Rao', 90, 'Classroom', 'ACTIVE'),
    ('Good Documentation Practices', 'All Departments', 'Priya Nair', 60, 'Classroom', 'ACTIVE'),
    ('Aseptic Gowning and Behaviour (Grade B/C)', 'Production', 'Vikram Desai', 120, 'Practical', 'ACTIVE'),
    ('Deviation and CAPA Management', 'Quality Assurance', 'Meera Shah', 60, 'Online', 'ACTIVE'),
    ('Handling of OOS Results', 'Quality Control', 'Rohan Mehta', 45, 'Classroom', 'DRAFT'),
]
plan_objs = []
for title, dept, trainer, mins, method, status in PLANS:
    plan_objs.append(TrainingPlan.objects.create(title=title, description=f'{title} — demonstration plan.',
                                                 department=dept, trainer=trainer, duration_minutes=mins,
                                                 method=method, status=status))
ASSIGN = [
    (0, 'rohan', 'COMPLETED', -20, -25, 92), (0, 'priya', 'PENDING', 9, None, None),
    (1, 'priya', 'COMPLETED', -30, -32, 88), (1, 'kiran', 'OVERDUE', -4, None, None),
    (1, 'vikram', 'PENDING', 14, None, None), (2, 'vikram', 'COMPLETED', -50, -52, 96),
    (3, 'priya', 'PENDING', 6, None, None), (3, 'meera', 'COMPLETED', -15, -17, 100),
    (2, 'kiran', 'OVERDUE', -10, None, None),
    (3, 'anita', 'PENDING', 5, None, None), (1, 'anita', 'PENDING', 11, None, None),
]
for pi, who, status, due, done, score in ASSIGN:
    TrainingAssignment.objects.create(plan=plan_objs[pi], user=U[who], due_date=d(due), status=status,
                                      completion_date=d(done) if done is not None else None, score=score,
                                      quiz_passed=bool(score and score >= 80))

# ---------------------------------------------------------------- risk management
RISKS = [
    ('supplier', 'Single source for Metformin HCl API', 'Supply interruption for the highest-volume product.',
     8, 5, 4, 'anita', 'open'),
    ('process', 'Granulation room HVAC reliability', 'Temperature excursions affect material quality.',
     7, 4, 3, 'vikram', 'mitigated'),
    ('regulatory', 'Data integrity gaps in laboratory systems', 'Regulatory observation risk (21 CFR Part 11).',
     9, 4, 5, 'rohan', 'open'),
    ('it', 'Unvalidated spreadsheet calculations', 'Wrong calculation could pass an OOS batch.',
     7, 5, 6, 'meera', 'open'),
    ('product', 'Cross-contamination between potent and non-potent lines', 'Patient safety.', 10, 2, 3, 'anita',
     'accepted'),
]
risk_objs = []
for cat, desc, effect, s, o, dt_, owner, status in RISKS:
    r = Risk.objects.create(created_by=U['anita'], site=site, category=cat, description=desc,
                            potential_effect=effect, severity=s, occurrence=o, detection=dt_, rpn_threshold=100,
                            owner=U[owner], status=status)
    risk_objs.append(r)
Mitigation.objects.create(created_by=U['anita'], site=site, risk=risk_objs[0],
                          description='Qualify a second API source (CC-0001).', action_owner=U['meera'],
                          due_date=d(30), status='open')
Mitigation.objects.create(created_by=U['anita'], site=site, risk=risk_objs[1], description='Fit alarm and replace belts.',
                          action_owner=U['vikram'], due_date=d(-5), completion_date=d(-6), status='completed')
Mitigation.objects.create(created_by=U['anita'], site=site, risk=risk_objs[3],
                          description='Move calculations into a validated LIMS module.', action_owner=U['rohan'],
                          due_date=d(-8), status='overdue')
ResidualRisk.objects.create(risk=risk_objs[1], residual_severity=7, residual_occurrence=2, residual_detection=3,
                            assessed_by=U['anita'])

# ---------------------------------------------------------------- suppliers
SUP = [
    ('Everest Chemicals Pvt. Ltd.', 'raw_material', 'India', 'pending', ['Metformin HCl'], None),
    ('Sunrise Active Ingredients', 'raw_material', 'India', 'qualified', ['Metformin HCl', 'Atorvastatin Calcium'], 300),
    ('PackWell Industries', 'packaging', 'India', 'qualified', ['Aluminium foil', 'PVC film'], 220),
    ('Zenith Contract Labs', 'service', 'India', 'conditional', ['Stability testing'], 1067),
    ('Alpine Excipients GmbH', 'raw_material', 'Germany', 'qualified', ['Microcrystalline cellulose'], 400),
    ('Rapid Cartons Ltd.', 'packaging', 'India', 'disqualified', ['Printed cartons'], 1200),
]
sup_objs = []
for name, cat, country, status, mats, qdays in SUP:
    s = Supplier.objects.create(created_by=U['meera'], site=site, name=name, category=cat, country=country,
                                status=status, approved_materials=mats,
                                qualification_date=d(-qdays) if qdays else None,
                                expiry_date=d(1095 - qdays) if qdays else None, contact_name='Procurement desk',
                                contact_email=f"qa@{name.split()[0].lower()}.example")
    sup_objs.append(s)
for s, (q, dl, rs) in zip(sup_objs[1:5], [(92, 95, 88), (85, 90, 80), (70, 75, 72), (96, 94, 90)]):
    Scorecard.objects.create(created_by=U['meera'], site=site, supplier=s, period='2026-Q3', quality_score=q,
                             delivery_score=dl, responsiveness_score=rs, overall_score=round((q + dl + rs) / 3, 1),
                             notes='Quarterly performance review.')
ASLEntry.objects.create(created_by=U['anita'], site=site, version='ASL-2026-03', effective_date=d(-60),
                        approved_by=U['anita'], esignature=esig(U['anita'], 'ASL', 'ASL-2026-03', 'approve'),
                        is_current=True)

# ---------------------------------------------------------------- batch records (MBR → BPR → release)
mbr = MasterBatchRecord.objects.create(
    created_by=U['anita'], site=site, product='Metformin HCl Tablets IP 500 mg', version='3.0', status='draft',
    effective_at=NOW - dt.timedelta(days=120), theoretical_yield=Decimal('250000'),
    yield_formula='(Actual tablets / Theoretical tablets) × 100', description='Direct compression, 500 mg, 250,000 tablets.')
STEPS = [
    ('Line clearance and QA verification', False, True, '', None, None),
    ('Dispense and verify API (Metformin HCl) weight', True, True, '125.0–126.5 kg', 125.0, 126.5),
    ('Blend for 20 minutes (blender speed)', True, False, '12–16 rpm', 12.0, 16.0),
    ('Lubrication — magnesium stearate addition', True, True, '1.20–1.30 kg', 1.20, 1.30),
    ('Compression — hardness check', True, False, '6.0–9.0 kP', 6.0, 9.0),
    ('Coating — inlet air temperature', False, False, '48–55 °C', 48.0, 55.0),
]
mbr_steps = []
for n, (desc, crit, es, rng, lo, hi) in enumerate(STEPS, start=1):
    mbr_steps.append(MBRStep.objects.create(mbr=mbr, step_number=n, description=desc, is_critical=crit,
                                            esig_required=es, expected_range=rng,
                                            lower_limit=Decimal(str(lo)) if lo is not None else None,
                                            upper_limit=Decimal(str(hi)) if hi is not None else None,
                                            is_manufacturing_data=lo is not None))
MasterBatchRecord.objects.filter(pk=mbr.pk).update(status='effective')  # steps are locked once effective
mbr.refresh_from_db()
for q in ['Was the product or process out of its defined range? Describe.',
          'Could the excursion affect identity, strength, purity or quality?',
          'Were other batches made with the same material or on the same equipment?']:
    ExcursionRiskCriterion.objects.create(created_by=U['anita'], site=site, question=q, order=len(q) % 5 + 1,
                                          expert_reviewed=False)


def build_bpr(batch_number, status, days, values, actual_yield=None):
    bpr = BatchProductionRecord.objects.create(created_by=U['vikram'], site=site, mbr=mbr, batch_number=batch_number,
                                               manufacture_date=d(days), status=status,
                                               actual_yield=Decimal(str(actual_yield)) if actual_yield else None)
    for step, val in zip(mbr_steps, values):
        if val is None:
            BPRStep.objects.create(bpr=bpr, mbr_step=step)
            continue
        BPRStep.objects.create(
            bpr=bpr, mbr_step=step, completed_by=U['vikram'], completed_at=NOW - dt.timedelta(days=abs(days)),
            actual_value=str(val), limit_check='not_checked' if step.lower_limit is None else 'in_range',
            esignature=esig(U['vikram'], 'BPRStep', f'{batch_number}-{step.step_number}', 'complete')
            if step.esig_required else None)
    return bpr


bpr_done = build_bpr('MET-2610-09', 'released', -22, ['OK', 125.8, 14, 1.25, 7.4, 51], 248600)
for param, lo, hi, res in [('Hardness', 6.0, 9.0, 7.4), ('Average weight (mg)', 640.0, 660.0, 651.2), ('Friability (%)', 0.0, 1.0, 0.3)]:
    IPQCCheck.objects.create(created_by=U['rohan'], site=site, bpr=bpr_done, parameter=param, frequency='Every 30 minutes',
                             lower_limit=Decimal(str(lo)), upper_limit=Decimal(str(hi)), result=Decimal(str(res)),
                             checked_by=U['rohan'], checked_at=NOW - dt.timedelta(days=22))
BatchRelease.objects.create(created_by=U['anita'], site=site, bpr=bpr_done, released_by=U['anita'],
                            esignature=esig(U['anita'], 'BatchRelease', bpr_done.batch_number, 'release'),
                            notes='QA review complete; all IPQC in range; no open deviations.')
build_bpr('MET-2611-04', 'in_progress', -2, ['OK', 125.9, 14, None, None, None])
build_bpr('MET-2611-06', 'issued', 1, [None] * 6)

# ---------------------------------------------------------------- logbooks, stability, EM
LB = [
    ('HPLC-01 usage logbook', 'instrument', 'HPLC-01', 'QC Lab 1', 'Quality Control'),
    ('Tablet Press 2 equipment logbook', 'equipment', 'TP-02', 'Compression suite', 'Production'),
    ('Granulation Room 2 area logbook', 'area', '', 'Granulation Room 2', 'Production'),
]
for name, typ, eq, loc, dept in LB:
    lb = Logbook.objects.create(created_by=U['priya'], site=site, name=name, logbook_type=typ, equipment_id=eq,
                                location=loc, department=dept)
    for k, (act, cond) in enumerate([('Daily start-up and system suitability check.', 'normal'),
                                     ('Cleaning after batch change.', 'normal'),
                                     ('Abnormal noise during run; engineering informed.', 'abnormal')]):
        LogbookEntry.objects.create(created_by=U['rohan'], site=site, logbook=lb, entry_date=d(-3 + k),
                                    entry_time=dt.time(9 + k, 15), activity=act, performed_by=U['rohan'],
                                    usage_hours=Decimal('3.5'), batch_lot='MET-2611-04', condition=cond,
                                    esignature=esig(U['rohan'], 'LogbookEntry', f'{lb.pk}-{k}', 'entry'))

sp = StabilityProtocol.objects.create(created_by=U['rohan'], site=site, product='Metformin HCl Tablets IP 500 mg',
                                      batch_lot='MET-2610-09', study_type='long_term',
                                      storage_condition='25 °C / 60 % RH', study_start_date=d(-90),
                                      planned_end_date=d(640), status='approved')
for tp, sched, actual, status in [('0 months', -90, -90, 'completed'), ('3 months', 0, None, 'pending'),
                                  ('6 months', 90, None, 'pending'), ('9 months', 180, None, 'pending')]:
    StabilityPullPoint.objects.create(created_by=U['rohan'], site=site, protocol=sp, time_point=tp,
                                      scheduled_date=d(sched), actual_date=d(actual) if actual is not None else None,
                                      status=status)
sp2 = StabilityProtocol.objects.create(created_by=U['rohan'], site=site, product='Amlodipine Besylate Tablets 5 mg',
                                       batch_lot='AML-2610-03', study_type='accelerated',
                                       storage_condition='40 °C / 75 % RH', study_start_date=d(-70),
                                       planned_end_date=d(110), status='approved')
for tp, sched, status in [('0 months', -70, 'completed'), ('1 month', -40, 'completed'), ('2 months', -10, 'overdue'),
                          ('3 months', 20, 'pending')]:
    StabilityPullPoint.objects.create(created_by=U['rohan'], site=site, protocol=sp2, time_point=tp,
                                      scheduled_date=d(sched), actual_date=d(sched) if status == 'completed' else None,
                                      status=status, oot_flag=(tp == '1 month'))

for area, cls, mtype, freq, action, alert in [
    ('Dispensing booth', 'C', 'viable', 'Weekly', 100, 50), ('Granulation Room 2', 'D', 'viable', 'Weekly', 200, 100),
    ('Compression suite', 'D', 'non_viable', 'Daily', 3520000, 352000),
    ('API filtration area', 'B', 'viable', 'Each shift', 10, 5),
]:
    plan = EMSamplingPlan.objects.create(created_by=U['priya'], site=site, area=area, classification=cls,
                                         monitoring_type=mtype, frequency=freq, action_limit=Decimal(action),
                                         alert_limit=Decimal(alert))
    for k, frac in enumerate([0.2, 0.35, 0.6, 1.12 if area.startswith('Granulation') else 0.4]):
        value = Decimal(str(round(action * frac, 1)))
        status = 'action' if value >= action else 'alert' if value >= alert else 'normal'
        EMResult.objects.create(created_by=U['priya'], site=site, sampling_plan=plan, sampling_date=d(-21 + k * 6),
                                sampled_by=U['priya'], result_value=value, result_status=status,
                                linked_deviation=dev_objs[0] if status == 'action' else None)

# ---------------------------------------------------------------- knowledge + AI governance + regulatory assessment
for title, body in SOP_TEXT.items():
    doc = doc_objs.get(title)
    for k, para in enumerate(body.split('\n\n')):
        head, _, text = para.partition('\n')
        SOPChunk.objects.create(sop_name=f'{doc.document_id if doc else "SOP"} — {title}', sop_version='1.0',
                                section_title=head, chunk_text=text or head, department=doc.department if doc else '',
                                effective_date=d(-200), is_active=True, uploaded_by=U['priya'])

FDA = [
    ('Your firm failed to thoroughly investigate any unexplained discrepancy or the failure of a batch to meet its '
     'specifications, whether or not the batch has been distributed.', '21 CFR 211.192', 'Oral solid dosage', 2023, '483'),
    ('The laboratory records do not include complete data derived from all tests, including raw data, graphs, '
     'charts and spectra.', '21 CFR 211.194(a)', 'Laboratory controls', 2022, 'warning_letter'),
    ('Written procedures for cleaning and maintenance of equipment are not followed.', '21 CFR 211.67',
     'Oral solid dosage', 2024, '483'),
    ('Computerised systems lack controls to prevent unauthorised access or changes to data.',
     '21 CFR 211.68(b)', 'Laboratory controls', 2024, 'warning_letter'),
]
for text, cfr, cat, year, outcome in FDA:
    FDA483Observation.objects.create(observation_text=text, cfr_section=cfr, product_category=cat, year=year,
                                     outcome=outcome, source_url='https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations')

ai1 = AiOutputRecord.objects.create(
    created_by=U['priya'], user=U['priya'], feature='SOP question', model='demo-seam', prompt_version='v1',
    input='What is the rule for reworking a batch that failed hardness?',
    sources=[{'sop': 'Deviation Management', 'section': '5.4 Investigation'}],
    output='A batch is not reworked until the deviation investigation identifies root cause and QA approves '
           'the rework plan. (Deviation Management §5.4)', outcome='shown')
AiReview.objects.create(created_by=U['meera'], output_record=ai1, decision='accept', reviewer=U['meera'],
                        final_text=ai1.output, diff='')
AiOutputRecord.objects.create(created_by=U['rohan'], user=U['rohan'], feature='SOP question', model='demo-seam', prompt_version='v1',
                              input='What is our SOP for pest-control logbook countersigning?', sources=[],
                              output='', outcome='no source found')
ai3 = AiOutputRecord.objects.create(
    created_by=U['priya'], user=U['priya'], feature='Deviation draft', model='demo-seam', prompt_version='v1',
    input='Draft a description for a temperature excursion in granulation.',
    sources=[{'sop': 'Deviation Management', 'section': '5.2 Initial assessment'}],
    output='Room temperature reached 29.4 °C for approximately 40 minutes against a 25 °C limit.', outcome='shown')
AiReview.objects.create(created_by=U['meera'], output_record=ai3, decision='edit', reviewer=U['meera'],
                        final_text='Room temperature reached 29.4 °C for approximately 40 minutes (limit 25 °C); '
                                   'material was on hold at the time.',
                        diff='- approximately 40 minutes\n+ approximately 40 minutes; material was on hold')

RegulatoryAssessment.objects.create(
    created_by=U['sneha'], site=site, title='Second API source for Metformin HCl',
    description='Does the change of API manufacturer trigger a regulatory variation?', change_control=change_objs[0],
    status='pending_ra', facts={'change_type': 'API source', 'markets': ['India', 'EU'], 'dmf_available': True},
    ruleset_version='draft-0.1', ruleset_expert_reviewed=False, triggers=['New API manufacturer'],
    basis=['Change of manufacturer of an active substance'], no_rule_matched=False,
    engine_statement='A variation may be required in regulated markets. Regulatory Affairs to confirm.')

# ---------------------------------------------------------------- shared action items
for who, action, cat, rtype, rid, status, due in [
    ('vikram', 'Replace drive belts on AHU-4 and AHU-5', 'implementation', 'Capa', capa_objs[0].capa_id, 'in_progress', 6),
    ('priya', 'Redesign BMR template with highlighted sign blocks', 'documentation', 'Capa', capa_objs[1].capa_id, 'open', 20),
    ('rohan', 'Train analysts on the revised weighing checklist', 'training', 'Capa', capa_objs[2].capa_id, 'closed', -12),
    ('sneha', 'Confirm variation category for the second API source', 'regulatory_filing', 'ChangeControl', change_objs[0].cc_id, 'open', 10),
]:
    ActionItem.objects.create(created_by=U['anita'], site=site, record_type=rtype, record_id=rid, action=action,
                              category=cat, assigned_to=U[who], due_date=d(due), status=status,
                              suggested_owner_role=U[who].role)

counts = {
    'users': User.objects.count(), 'documents': Document.objects.count(), 'deviations': Deviation.objects.count(),
    'capa': Capa.objects.count(), 'change': ChangeControl.objects.count(), 'audits': Audit.objects.count(),
    'complaints': Complaint.objects.count(), 'oos': OOSInvestigation.objects.count(), 'nc': NCReport.objects.count(),
    'risks': Risk.objects.count(), 'suppliers': Supplier.objects.count(), 'samples': Sample.objects.count(),
    'bprs': BatchProductionRecord.objects.count(), 'training': TrainingAssignment.objects.count(),
}
print('Seeded:', counts)
