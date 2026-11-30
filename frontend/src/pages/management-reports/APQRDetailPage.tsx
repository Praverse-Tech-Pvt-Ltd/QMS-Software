import { useParams, useNavigate } from "react-router-dom";
import { useState, useEffect } from "react";
import {
  Box, Typography, Chip, Button, CircularProgress, Alert,
  Card, CardContent, Grid, Divider, IconButton,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import DownloadIcon from "@mui/icons-material/Download";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import { reportsService, type APQRReport } from "../../services/reports.service";
import { color as T } from "../../theme/tokens";
import { apiErrorMessage } from "../../utils/apiError";

const STATUS_COLORS: Record<string, { bg: string; color: string }> = {
  draft: { bg: T.warningSoft, color: T.warning },
  under_review: { bg: T.accentSoft, color: T.accent },
  approved: { bg: T.successSoft, color: T.success },
};

export default function APQRDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [report, setReport] = useState<APQRReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    reportsService.getAPQR(id)
      .then(setReport)
      .catch((e) => setError(apiErrorMessage(e, "Failed to load APQR report.")))
      .finally(() => setLoading(false));
  }, [id]);

  const handleExport = async () => {
    if (!id) return;
    try {
      const blob = await reportsService.exportAPQR(id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `APQR-${report ? `${report.product}-${new Date(report.period_start).getFullYear()}` : id}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(apiErrorMessage(e, "Export failed. The APQR content may not be generated yet."));
    }
  };

  if (loading) return <Box sx={{ p: 4, textAlign: "center" }}><CircularProgress /></Box>;
  if (error) return <Alert severity="error" sx={{ m: 3 }}>{error}</Alert>;
  if (!report) return null;

  const statusStyle = STATUS_COLORS[report.status] || { bg: T.canvas, color: T.textSecondary };
  const { content } = report;
  // Missing counts render "—" rather than a fake 0, so contract gaps stay visible.
  const count = (n: number | undefined) => (n === undefined ? "—" : n);

  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 3 }}>
        <IconButton onClick={() => navigate("/reports/apqr")}><ArrowBackIcon /></IconButton>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h5" fontWeight={600}>
            APQR — {report.product}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Period: {report.period_start} to {report.period_end}
          </Typography>
        </Box>
        <Chip label={report.status_display}
          sx={{ bgcolor: statusStyle.bg, color: statusStyle.color, fontWeight: 600 }} />
        <Button variant="outlined" startIcon={<DownloadIcon />} onClick={handleExport}>
          Export PDF
        </Button>
      </Box>

      <Grid container spacing={3}>
        {/* Key Metrics */}
        <Grid size={{ xs: 12 }}>
          <Grid container spacing={2}>
            {[
              { label: "Deviations", value: count(content.deviations?.total), color: T.accent },
              { label: "CAPAs (Closed / Total)", value: content.capas ? `${content.capas.closed} / ${content.capas.total}` : "—", color: T.success },
              { label: "OOS Investigations", value: count(content.oos?.total), color: T.error },
              { label: "Complaints", value: count(content.complaints?.total), color: T.warning },
            ].map((k) => (
              <Grid size={{ xs: 12, sm: 6, md: 3 }} key={k.label}>
                <Card sx={{ borderRadius: 0, border: `1px solid ${k.color}20`, textAlign: "center" }}>
                  <CardContent sx={{ p: 2 }}>
                    <Typography variant="caption" color="text.secondary" fontWeight={600}>{k.label}</Typography>
                    <Typography variant="h4" fontWeight={600} color={k.color}>{k.value}</Typography>
                  </CardContent>
                </Card>
              </Grid>
            ))}
          </Grid>
        </Grid>

        {/* Report Details */}
        <Grid size={{ xs: 12, md: 8 }}>
          <Card sx={{ borderRadius: 0 }}>
            <CardContent>
              <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>Report Details</Typography>
              <Divider sx={{ mb: 2 }} />
              {[
                { label: "Product", value: report.product },
                { label: "Period Start", value: report.period_start },
                { label: "Period End", value: report.period_end },
                { label: "Status", value: report.status_display },
                { label: "Generated", value: new Date(report.generated_at).toLocaleDateString() },
                { label: "Approved By", value: report.approved_by === null ? null : `User #${report.approved_by}` },
              ].map(({ label, value }) => (
                <Box key={label} sx={{ display: "flex", mb: 1.5 }}>
                  <Typography variant="body2" color="text.secondary" sx={{ width: 160, flexShrink: 0 }}>{label}</Typography>
                  <Typography variant="body2" fontWeight={500} sx={{ minWidth: 0, overflowWrap: "anywhere" }}>{value || "—"}</Typography>
                </Box>
              ))}
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 4 }}>
          <Card sx={{ borderRadius: 0, height: "100%" }}>
            <CardContent>
              <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>APQR Sections</Typography>
              {([
                ["Product Summary", content.product_summary],
                ["Deviations", content.deviations],
                ["CAPAs", content.capas],
                ["OOS Investigations", content.oos],
                ["Complaints", content.complaints],
                ["Recommendations", content.recommendations?.length],
              ] as const).map(([section, present]) => (
                <Box key={section} sx={{ display: "flex", alignItems: "center", gap: 1, mb: 1 }}>
                  <CheckCircleIcon sx={{ fontSize: 16, color: present ? T.success : T.border }} />
                  <Typography variant="body2">{section}</Typography>
                </Box>
              ))}
            </CardContent>
          </Card>
        </Grid>

        {content.product_summary && (
          <Grid size={{ xs: 12 }}>
            <Card sx={{ borderRadius: 0 }}>
              <CardContent>
                <Typography variant="subtitle2" fontWeight={600} sx={{ mb: 1 }}>Product Summary</Typography>
                <Typography variant="body2" color="text.secondary">{content.product_summary}</Typography>
              </CardContent>
            </Card>
          </Grid>
        )}

        {content.recommendations && content.recommendations.length > 0 && (
          <Grid size={{ xs: 12 }}>
            <Card sx={{ borderRadius: 0 }}>
              <CardContent>
                <Typography variant="subtitle2" fontWeight={600} sx={{ mb: 1 }}>Recommendations</Typography>
                <Box component="ol" sx={{ m: 0, pl: 3 }}>
                  {content.recommendations.map((rec) => (
                    <Typography component="li" variant="body2" color="text.secondary" key={rec} sx={{ mb: 0.5 }}>{rec}</Typography>
                  ))}
                </Box>
              </CardContent>
            </Card>
          </Grid>
        )}
      </Grid>
    </Box>
  );
}
