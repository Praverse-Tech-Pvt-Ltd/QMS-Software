import { Box, Button, Typography, Chip, CircularProgress, Alert, Tabs, Tab } from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import ModuleTable, { type ColumnDef } from "../../components/common/ModuleTable";
import {
  laboratoryService, instrumentsService, type Sample, type TestRequest, type Instrument,
} from "../../services/laboratory.service";
import InstrumentCalibrationDialog from "../../components/laboratory/InstrumentCalibrationDialog";
import { color as T } from "../../theme/tokens";

const INSTRUMENT_STATUS_COLORS: Record<string, { bg: string; color: string }> = {
  active: { bg: T.successSoft, color: T.success },
  due: { bg: T.warningSoft, color: T.warning },
  overdue: { bg: T.errorSoft, color: T.error },
  out_of_service: { bg: T.canvas, color: T.textSecondary },
};

const INSTRUMENT_COLUMNS: ColumnDef<Instrument>[] = [
  { field: "instrument_id", headerName: "Instrument #", width: 130 },
  { field: "name", headerName: "Name", width: 220 },
  { field: "department", headerName: "Department", width: 150 },
  { field: "last_calibration_date", headerName: "Last Calibration", width: 150 },
  { field: "next_calibration_date", headerName: "Next Calibration", width: 150 },
  {
    field: "status",
    headerName: "Status",
    width: 140,
    renderCell: (row) => {
      const c = INSTRUMENT_STATUS_COLORS[row.status] || INSTRUMENT_STATUS_COLORS.active;
      return <Chip label={row.status_display} size="small" sx={{ bgcolor: c.bg, color: c.color, fontWeight: 600 }} />;
    },
  },
];

const SAMPLE_COLUMNS: ColumnDef<Sample>[] = [
  { field: "sample_number", headerName: "Sample #", width: 140 },
  { field: "product", headerName: "Product", width: 220 },
  { field: "sample_type_display", headerName: "Type", width: 150 },
  { field: "batch_lot", headerName: "Batch/Lot", width: 130 },
  { field: "received_date", headerName: "Received", width: 130 },
  {
    field: "status_display",
    headerName: "Status",
    width: 120,
    renderCell: (row) => <Chip label={row.status_display} size="small" />,
  },
];

const TEST_COLUMNS: ColumnDef<TestRequest>[] = [
  { field: "test_name", headerName: "Test", width: 260 },
  { field: "method", headerName: "Method", width: 180, renderCell: (row) => row.method || "—" },
  { field: "due_date", headerName: "Due Date", width: 130, renderCell: (row) => row.due_date ?? "—" },
  {
    field: "status_display",
    headerName: "Status",
    width: 130,
    renderCell: (row) => <Chip label={row.status_display} size="small" />,
  },
];

export default function LaboratoryListPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState(0);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [tests, setTests] = useState<TestRequest[]>([]);
  const [instruments, setInstruments] = useState<Instrument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedInstrument, setSelectedInstrument] = useState<Instrument | null>(null);

  const loadInstruments = () => instrumentsService.list().then(setInstruments);

  useEffect(() => {
    Promise.all([laboratoryService.listSamples(), laboratoryService.listTestRequests(), instrumentsService.list()])
      .then(([s, t, i]) => { setSamples(s); setTests(t); setInstruments(i); })
      .catch(() => setError("Failed to load laboratory data."))
      .finally(() => setLoading(false));
  }, []);

  const newButtonLabel = tab === 0 ? "Create Sample" : tab === 1 ? "New Test Request" : null;

  return (
    <Box>
      <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 2 }}>
        <Typography variant="h5" fontWeight={600}>Laboratory</Typography>
        {newButtonLabel && (
          <Button variant="contained" startIcon={<AddIcon />}
            onClick={() => navigate(tab === 0 ? "/laboratory/samples/new" : "/laboratory/tests/new")}
            sx={{ bgcolor: T.accent, "&:hover": { bgcolor: T.accentHover } }}>
            {newButtonLabel}
          </Button>
        )}
      </Box>
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: `1px solid ${T.border}` }}>
        <Tab label="Samples" />
        <Tab label="Test Requests" />
        <Tab label="Instruments" />
      </Tabs>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {loading ? <CircularProgress /> : tab === 0 ? (
        <ModuleTable columns={SAMPLE_COLUMNS} rows={samples} onView={(id) => navigate(`/laboratory/samples/${id}`)} />
      ) : tab === 1 ? (
        <ModuleTable columns={TEST_COLUMNS} rows={tests} onView={(id) => navigate(`/laboratory/tests/${id}`)} />
      ) : (
        <ModuleTable
          columns={INSTRUMENT_COLUMNS}
          rows={instruments}
          onView={(id) => setSelectedInstrument(instruments.find((i) => i.id === id) || null)}
        />
      )}

      {selectedInstrument && (
        <InstrumentCalibrationDialog
          instrument={selectedInstrument}
          open={!!selectedInstrument}
          onClose={() => setSelectedInstrument(null)}
          onUpdated={loadInstruments}
        />
      )}
    </Box>
  );
}
