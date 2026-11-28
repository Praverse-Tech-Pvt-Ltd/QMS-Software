import { Box, Typography, Grid, CircularProgress, Alert, Card, CardContent, Button, Chip, Tabs, Tab } from "@mui/material";
import DownloadIcon from "@mui/icons-material/Download";
import { useEffect, useState } from "react";
import { reportsService, type ManagementReviewKPIs } from "../../services/reports.service";
import SPCChart from "../../components/reports/SPCChart";
import { color as T } from "../../theme/tokens";
import { apiErrorMessage } from "../../utils/apiError";

interface KPICardProps {
  title: string;
  total: number;
  /** undefined = chip not applicable; null = backend could not compute it (shown as "—"). */
  open?: number | null;
  overdue?: number | null;
  color: string;
  openLabel?: string;
  overdueLabel?: string;
  /** Replaces the headline number, e.g. a compliance percentage. */
  headline?: string;
}

function KPICard({ title, total, open, overdue, color, headline, openLabel = "Open", overdueLabel = "Overdue" }: KPICardProps) {
  return (
    <Card sx={{ borderRadius: 0, border: `1px solid ${color}30`, height: "100%" }}>
      <CardContent>
        <Typography variant="caption" color="text.secondary" fontWeight={600} textTransform="uppercase" letterSpacing={0.5}>
          {title}
        </Typography>
        <Typography variant="h3" fontWeight={600} color={color} sx={{ my: 1 }}>{headline ?? total}</Typography>
        <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
          {open !== undefined && (
            <Chip label={`${open ?? "—"} ${openLabel}`} size="small" sx={{ bgcolor: T.warningSoft, color: T.warning, fontSize: "0.7rem" }} />
          )}
          {overdue === null && (
            <Chip label={`— ${overdueLabel}`} size="small" sx={{ bgcolor: T.canvas, color: T.textSecondary, fontSize: "0.7rem" }} />
          )}
          {overdue !== undefined && overdue !== null && overdue > 0 && (
            <Chip label={`${overdue} ${overdueLabel}`} size="small" sx={{ bgcolor: T.errorSoft, color: T.error, fontSize: "0.7rem" }} />
          )}
        </Box>
      </CardContent>
    </Card>
  );
}

export default function ManagementReviewPage() {
  const [kpis, setKPIs] = useState<ManagementReviewKPIs | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState(0);

  useEffect(() => {
    reportsService.getManagementReview()
      .then(setKPIs)
      .catch((e) => setError(apiErrorMessage(e, "Failed to load management review data.")))
      .finally(() => setLoading(false));
  }, []);

  const handleExport = async () => {
    try {
      const blob = await reportsService.exportManagementReview(String(new Date().getFullYear()));
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = "management-review.pdf"; a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(apiErrorMessage(e, "Export failed."));
    }
  };

  return (
    <Box>
      <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 3 }}>
        <Box>
          <Typography variant="h5" fontWeight={600}>Management Review Dashboard</Typography>
          {kpis && (
            <Typography variant="body2" color="text.secondary">
              Period: {kpis.period_start} – {kpis.period_end}
            </Typography>
          )}
        </Box>
        <Button variant="outlined" startIcon={<DownloadIcon />} onClick={handleExport}>
          Export PDF
        </Button>
      </Box>
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 3, borderBottom: `1px solid ${T.border}` }}>
        <Tab label="Overview" />
        <Tab label="SPC" />
      </Tabs>

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      {tab === 1 ? (
        <SPCChart />
      ) : loading ? <CircularProgress /> : kpis ? (
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, sm: 6, md: 4 }}>
            <KPICard title="Deviations" total={kpis.deviations.total} open={kpis.deviations.open} overdue={kpis.deviations.overdue} color={T.accent} />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 4 }}>
            <KPICard title="CAPAs" total={kpis.capas.total} open={kpis.capas.open} overdue={kpis.capas.overdue} color={T.success} />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 4 }}>
            <KPICard title="Complaints" total={kpis.complaints.total} open={kpis.complaints.critical} openLabel="Critical" overdue={kpis.complaints.overdue} color={T.error} />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 4 }}>
            <KPICard title="Audits" total={kpis.audits.total} open={kpis.audits.open_findings} openLabel="Open Findings" overdue={kpis.audits.critical_findings} overdueLabel="Critical" color={T.warning} />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 4 }}>
            <KPICard title="Risks (Critical/High)" total={kpis.risks.total} open={kpis.risks.critical} openLabel="Critical" overdue={kpis.risks.high} overdueLabel="High" color={T.accent} />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 4 }}>
            <KPICard title="Training Compliance" total={kpis.training.total_assignments} overdue={kpis.training.overdue} color={T.info}
              headline={kpis.training.compliance_rate === null ? "—" : `${kpis.training.compliance_rate.toFixed(1)}%`} />
          </Grid>
        </Grid>
      ) : null}
    </Box>
  );
}
