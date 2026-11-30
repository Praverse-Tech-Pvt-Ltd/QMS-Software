import { Box, Button, Typography, Chip, CircularProgress, Alert, Tabs, Tab } from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import ModuleTable, { type ColumnDef } from "../../components/common/ModuleTable";
import { batchRecordsService, type MasterBatchRecord, type BatchProductionRecord } from "../../services/batchRecords.service";

const statusChip = (status?: string, display?: string) => (
  <Chip label={display || status} size="small" sx={{ textTransform: "capitalize" }} />
);

// Columns follow the Django serializers (MasterBatchRecordSerializer / BatchProductionRecordSerializer).
const MBR_COLUMNS: ColumnDef<MasterBatchRecord>[] = [
  { field: "product", headerName: "Product", width: 260 },
  { field: "version", headerName: "Version", width: 90 },
  { field: "variant", headerName: "Variant", width: 110, renderCell: (row) => row.variant || "—" },
  { field: "status", headerName: "Status", width: 130, renderCell: (row) => statusChip(row.status, row.status_display) },
  {
    field: "effective_at", headerName: "Effective from", width: 150,
    renderCell: (row) => (row.effective_at ? new Date(row.effective_at).toLocaleDateString() : "—"),
  },
  { field: "theoretical_yield", headerName: "Theoretical yield", width: 150, renderCell: (row) => row.theoretical_yield ?? "—" },
];

const BPR_COLUMNS: ColumnDef<BatchProductionRecord>[] = [
  { field: "batch_number", headerName: "Batch #", width: 160 },
  { field: "manufacture_date", headerName: "Mfg Date", width: 130, renderCell: (row) => row.manufacture_date ?? "—" },
  { field: "status", headerName: "Status", width: 140, renderCell: (row) => statusChip(row.status, row.status_display) },
  { field: "actual_yield", headerName: "Actual yield", width: 130, renderCell: (row) => row.actual_yield ?? "—" },
];

export default function BatchRecordsListPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState(0);
  const [mbrs, setMBRs] = useState<MasterBatchRecord[]>([]);
  const [bprs, setBPRs] = useState<BatchProductionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([batchRecordsService.listMBR(), batchRecordsService.listBPR()])
      .then(([m, b]) => { setMBRs(m); setBPRs(b); })
      .catch(() => setError("Failed to load batch records."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 2 }}>
        <Typography variant="h5" fontWeight={700}>Batch Records</Typography>
        <Button variant="contained" startIcon={<AddIcon />}
          onClick={() => navigate(tab === 0 ? "/batch-records/mbr/new" : "/batch-records/bpr/new")}
          sx={{ bgcolor: "var(--q-em)", "&:hover": { bgcolor: "var(--q-em-l)" } }}>
          {tab === 0 ? "New MBR" : "New BPR"}
        </Button>
      </Box>
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: "1px solid var(--q-edge)" }}>
        <Tab label="Master Batch Records" />
        <Tab label="Batch Production Records" />
      </Tabs>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {loading ? <CircularProgress /> : tab === 0 ? (
        <ModuleTable columns={MBR_COLUMNS} rows={mbrs} onView={(id) => navigate(`/batch-records/mbr/${id}`)} />
      ) : (
        <ModuleTable columns={BPR_COLUMNS} rows={bprs} onView={(id) => navigate(`/batch-records/bpr/${id}`)} />
      )}
    </Box>
  );
}
