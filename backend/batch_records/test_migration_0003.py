from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

BEFORE = [('batch_records', '0002_historicalipqccheck_ipqccheck')]
AFTER = [('batch_records', '0003_site_unique_mbr_and_step_history')]


class Migration0003Tests(TransactionTestCase):
    """
    Approvals #8: test the migration - record counts, no data loss, legacy rows preserved, rollback.
    Existing rows are NOT given invented history: legacy steps simply have no history rows
    (their origin is unknown, never guessed).
    """

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tables(self):
        return set(connection.introspection.table_names())

    def setUp(self):
        old = self.migrate(BEFORE)
        user = old.get_model('accounts', 'User').objects.create(username='legacy', password='x')
        mbr_model = old.get_model('batch_records', 'MasterBatchRecord')
        step_model = old.get_model('batch_records', 'MBRStep')
        self.mbrs = [mbr_model.objects.create(product=f'P{i}', version='1', created_by=user) for i in range(3)]
        for m in self.mbrs:
            step_model.objects.create(mbr=m, step_number=1, description='legacy step')
        self.counts = (mbr_model.objects.count(), step_model.objects.count())

    def tearDown(self):
        # leave the test DB at the latest migrations for whatever runs next
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_forward_preserves_rows_and_adds_history_and_constraints(self):
        new = self.migrate(AFTER)
        mbr_model = new.get_model('batch_records', 'MasterBatchRecord')
        step_model = new.get_model('batch_records', 'MBRStep')
        self.assertEqual((mbr_model.objects.count(), step_model.objects.count()), self.counts)
        # legacy steps have no history rows: unknown origin is left unknown, not invented
        self.assertEqual(new.get_model('batch_records', 'HistoricalMBRStep').objects.count(), 0)
        for table in ('batch_records_historicalmbrstep', 'batch_records_historicalbprstep', 'batch_records_historicalbatchrelease'):
            self.assertIn(table, self.tables())
        # site-less duplicates are still refused (conditional constraint), even though NULLs are distinct
        existing = mbr_model.objects.first()
        with self.assertRaises(IntegrityError), transaction.atomic():
            mbr_model.objects.create(product=existing.product, version=existing.version, created_by_id=existing.created_by_id)

    def test_rollback_restores_old_schema_and_keeps_rows(self):
        self.migrate(AFTER)
        old = self.migrate(BEFORE)
        mbr_model = old.get_model('batch_records', 'MasterBatchRecord')
        step_model = old.get_model('batch_records', 'MBRStep')
        self.assertEqual((mbr_model.objects.count(), step_model.objects.count()), self.counts)
        self.assertNotIn('batch_records_historicalmbrstep', self.tables())
        # the original (product, version) uniqueness is back
        first = mbr_model.objects.first()
        with self.assertRaises(IntegrityError), transaction.atomic():
            mbr_model.objects.create(product=first.product, version=first.version, created_by_id=first.created_by_id)


class Migration0005Tests(TransactionTestCase):
    """Controlled-revision fields: existing MBRs become 'original, no revision' with nothing lost; rollback is clean."""

    B4 = [('batch_records', '0004_mbr_source_template')]
    B5 = [('batch_records', '0005_mbr_controlled_revisions')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_forward_and_back_keep_rows(self):
        old = self.migrate(self.B4)
        user = old.get_model('accounts', 'User').objects.create(username='legacy', password='x')
        mbr_model = old.get_model('batch_records', 'MasterBatchRecord')
        for i in range(3):
            mbr_model.objects.create(product=f'P{i}', version='1', status='approved', created_by=user)
        new = self.migrate(self.B5)
        mbrs = new.get_model('batch_records', 'MasterBatchRecord').objects.all()
        self.assertEqual(mbrs.count(), 3)
        self.assertTrue(all(m.supersedes_id is None and m.change_control_id is None and m.revision_reason == '' for m in mbrs))
        self.assertTrue(all(m.status == 'approved' for m in mbrs))          # statuses untouched
        back = self.migrate(self.B4)
        self.assertEqual(back.get_model('batch_records', 'MasterBatchRecord').objects.count(), 3)


class Migration0006Tests(TransactionTestCase):
    """Excursions + numeric limits: legacy steps keep their rows and are reported as 'not checked', never 'in range'."""

    B5 = [('batch_records', '0005_mbr_controlled_revisions')]
    B6 = [('batch_records', '0006_excursions_and_step_limits')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_forward_and_back_keep_rows(self):
        old = self.migrate(self.B5)
        user = old.get_model('accounts', 'User').objects.create(username='legacy', password='x')
        mbr = old.get_model('batch_records', 'MasterBatchRecord').objects.create(product='P', version='1', created_by=user)
        step = old.get_model('batch_records', 'MBRStep').objects.create(mbr=mbr, step_number=1, description='s', expected_range='1-2')
        bpr = old.get_model('batch_records', 'BatchProductionRecord').objects.create(
            mbr=mbr, batch_number='B1', manufacture_date='2026-01-01', created_by=user)
        old.get_model('batch_records', 'BPRStep').objects.create(bpr=bpr, mbr_step=step, actual_value='5')
        new = self.migrate(self.B6)
        legacy_step = new.get_model('batch_records', 'MBRStep').objects.get()
        self.assertEqual((legacy_step.lower_limit, legacy_step.upper_limit, legacy_step.expected_range), (None, None, '1-2'))
        legacy_result = new.get_model('batch_records', 'BPRStep').objects.get()
        self.assertEqual((legacy_result.actual_value, legacy_result.limit_check), ('5', ''))   # unknown, not 'in_range'
        self.assertEqual(new.get_model('batch_records', 'Excursion').objects.count(), 0)         # nothing back-filled
        back = self.migrate(self.B5)
        self.assertEqual(back.get_model('batch_records', 'BPRStep').objects.count(), 1)


class Migration0007Tests(TransactionTestCase):
    """Excursion assessment fields: existing open excursions stay open and un-assessed (nothing decided for QA)."""

    B6 = [('batch_records', '0006_excursions_and_step_limits')]
    B7 = [('batch_records', '0007_excursion_assessment_and_risk_criteria')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_existing_excursions_are_not_pre_decided(self):
        from django.utils import timezone
        old = self.migrate(self.B6)
        user = old.get_model('accounts', 'User').objects.create(username='legacy', password='x')
        mbr = old.get_model('batch_records', 'MasterBatchRecord').objects.create(product='P', version='1', created_by=user)
        step = old.get_model('batch_records', 'MBRStep').objects.create(mbr=mbr, step_number=1, description='s')
        bpr = old.get_model('batch_records', 'BatchProductionRecord').objects.create(
            mbr=mbr, batch_number='B1', manufacture_date='2026-01-01', created_by=user)
        bstep = old.get_model('batch_records', 'BPRStep').objects.create(bpr=bpr, mbr_step=step, actual_value='9')
        old.get_model('batch_records', 'Excursion').objects.create(
            bpr=bpr, bpr_step=bstep, entered_value='9', numeric_value='9', direction='below', is_critical=True,
            recorded_by=user, detected_at=timezone.now(), created_by=user)
        new = self.migrate(self.B7)
        exc = new.get_model('batch_records', 'Excursion').objects.get()
        self.assertEqual((exc.status, exc.deviation_required, exc.severity, exc.criteria_status, exc.deviation_id),
                         ('open', None, '', '', None))
        self.assertEqual(new.get_model('batch_records', 'ExcursionRiskCriterion').objects.count(), 0)   # no criteria shipped
        back = self.migrate(self.B6)
        self.assertEqual(back.get_model('batch_records', 'Excursion').objects.count(), 1)


class Migration0008Tests(TransactionTestCase):
    """Corrections: legacy step values become their own 'original' (they were never corrected); nothing is altered."""

    B7 = [('batch_records', '0007_excursion_assessment_and_risk_criteria')]
    B8 = [('batch_records', '0008_step_corrections_and_original_value')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_backfill_and_rollback(self):
        old = self.migrate(self.B7)
        user = old.get_model('accounts', 'User').objects.create(username='legacy', password='x')
        mbr = old.get_model('batch_records', 'MasterBatchRecord').objects.create(product='P', version='1', created_by=user)
        steps = [old.get_model('batch_records', 'MBRStep').objects.create(mbr=mbr, step_number=i, description='s') for i in (1, 2)]
        bpr = old.get_model('batch_records', 'BatchProductionRecord').objects.create(
            mbr=mbr, batch_number='B1', manufacture_date='2026-01-01', created_by=user)
        old_step = old.get_model('batch_records', 'BPRStep')
        old_step.objects.create(bpr=bpr, mbr_step=steps[0], actual_value='42')
        old_step.objects.create(bpr=bpr, mbr_step=steps[1], actual_value='')           # nothing recorded: stays empty
        new = self.migrate(self.B8)
        rows = {r.mbr_step_id: r for r in new.get_model('batch_records', 'BPRStep').objects.all()}
        self.assertEqual((rows[steps[0].pk].actual_value, rows[steps[0].pk].original_value), ('42', '42'))
        self.assertEqual((rows[steps[1].pk].actual_value, rows[steps[1].pk].original_value), ('', ''))
        self.assertTrue(all(s.is_manufacturing_data for s in new.get_model('batch_records', 'MBRStep').objects.all()))  # conservative
        back = self.migrate(self.B7)
        self.assertEqual(back.get_model('batch_records', 'BPRStep').objects.count(), 2)


class Migration0009Tests(TransactionTestCase):
    """Variant + effective lifecycle: no existing MBR changes status; variant starts empty; rollback keeps rows."""

    B8 = [('batch_records', '0008_step_corrections_and_original_value')]
    B9 = [('batch_records', '0009_variant_and_effective_lifecycle')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_statuses_are_not_promoted_and_variant_starts_empty(self):
        old = self.migrate(self.B8)
        user = old.get_model('accounts', 'User').objects.create(username='legacy', password='x')
        mbr_model = old.get_model('batch_records', 'MasterBatchRecord')
        for version, status in (('1', 'draft'), ('2', 'approved'), ('3', 'obsolete')):
            mbr_model.objects.create(product='P', version=version, status=status, created_by=user)
        new = self.migrate(self.B9)
        rows = {m.version: m for m in new.get_model('batch_records', 'MasterBatchRecord').objects.all()}
        self.assertEqual({v: m.status for v, m in rows.items()}, {'1': 'draft', '2': 'approved', '3': 'obsolete'})   # nothing promoted
        self.assertTrue(all(m.variant == '' and m.effective_at is None for m in rows.values()))                   # unknown, not guessed
        back = self.migrate(self.B8)
        self.assertEqual(back.get_model('batch_records', 'MasterBatchRecord').objects.count(), 3)
