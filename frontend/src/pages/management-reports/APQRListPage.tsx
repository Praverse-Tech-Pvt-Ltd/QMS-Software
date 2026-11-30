import { useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { useSnackbar } from "notistack";
import {
  Alert, Autocomplete, Box, Button, Card, CardContent, CircularProgress, Divider, Grid,
  Link, MenuItem, TextField, Typography,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { reportsService, type APQRReport } from "../../services/reports.service";
import { useProductOptions } from "../../hooks/useProductOptions";
import { useRole } from "../../app/providers/RoleProvider";
import { apiErrorMessage } from "../../utils/apiError";
import { color as T } from "../../theme/tokens";

/** Roles the backend accepts for APQRGenerateView. UX only — the server is authoritative. */
const GENERATE_ROLES = ["Admin", "QA Head", "QA Manager"];

const currentYear = new Date().getFullYear();
const YEARS = Array.from({ length: 10 }, (_, i) => currentYear - i);

export default function APQRListPage() {
  const navigate = useNavigate();
  const { enqueueSnackbar } = useSnackbar();
  const { role } = useRole();
  const canGenerate = !!role && GENERATE_ROLES.includes(role);
  const { options: productOptions, loading: productsLoading } = useProductOptions();

  const [product, setProduct] = useState("");
  const [year, setYear] = useState<number>(currentYear);
  const [touched, setTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Reports generated during this visit. There is no list endpoint to load older ones.
  const [generated, setGenerated] = useState<APQRReport[]>([]);

  const productError = touched && !product.trim();

  const handleGenerate = async () => {
    setTouched(true);
    if (!product.trim() || !Number.isInteger(year)) return;
    setSubmitting(true);
    setError(null);
    try {
      const report = await reportsService.generateAPQR({ product: product.trim(), year });
      enqueueSnackbar(`APQR generated for ${report.product} (${year})`, { variant: "success" });
      setGenerated((prev) => [report, ...prev]);
      navigate(`/reports/apqr/${report.id}`);
    } catch (e) {
      setError(apiErrorMessage(e, "APQR generation failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Box>
      <Typography variant="h5" fontWeight={600}>Annual Product Quality Review</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: 720 }}>
        An APQR consolidates a product's deviations, CAPAs, OOS investigations and complaints for a
        calendar year so that quality trends and recommendations can be reviewed.
      </Typography>

      <Grid container spacing={3}>
        <Grid size={{ xs: 12, md: 5 }}>
          <Card sx={{ borderRadius: 0 }}>
            <CardContent>
              <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>Generate APQR</Typography>
              <Divider sx={{ mb: 2 }} />
              {!canGenerate ? (
                <Alert severity="info">
                  Only Admin, QA Head and QA Manager roles can generate an APQR.
                </Alert>
              ) : (
                <Box component="form" noValidate onSubmit={(e) => { e.preventDefault(); handleGenerate(); }}
                  sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
                  {error && <Alert severity="error" onClose={() => setError(null)}>{error}</Alert>}
                  <Autocomplete
                    freeSolo
                    options={productOptions}
                    loading={productsLoading}
                    inputValue={product}
                    onInputChange={(_, v) => setProduct(v)}
                    renderInput={(params) => (
                      <TextField {...params} label="Product" required
                        error={productError}
                        helperText={productError ? "Product is required" : "Pick a product seen on laboratory samples or type a name"}
                        slotProps={{
                          input: {
                            ...params.InputProps,
                            endAdornment: (<>{productsLoading && <CircularProgress size={16} />}{params.InputProps.endAdornment}</>),
                          },
                        }} />
                    )}
                  />
                  <TextField select label="Year" value={year} required
                    onChange={(e) => setYear(Number(e.target.value))}
                    helperText="Covers 1 January to 31 December of the selected year">
                    {YEARS.map((y) => <MenuItem key={y} value={y}>{y}</MenuItem>)}
                  </TextField>
                  <Button type="submit" variant="contained" startIcon={submitting ? <CircularProgress size={16} color="inherit" /> : <AddIcon />}
                    disabled={submitting}
                    sx={{ alignSelf: "flex-start", bgcolor: T.accent, "&:hover": { bgcolor: T.accentHover } }}>
                    {submitting ? "Generating..." : "Generate APQR"}
                  </Button>
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 7 }}>
          <Card sx={{ borderRadius: 0 }}>
            <CardContent>
              <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>Reports</Typography>
              <Divider sx={{ mb: 2 }} />
              {generated.length === 0 ? (
                <Alert severity="info">
                  The server does not yet provide a list of existing APQR reports, so earlier reports
                  cannot be shown here. Reports you generate in this session appear below; each opens
                  from its detail link.
                </Alert>
              ) : (
                generated.map((r) => (
                  <Box key={r.id} sx={{ display: "flex", justifyContent: "space-between", gap: 2, py: 1 }}>
                    <Link component={RouterLink} to={`/reports/apqr/${r.id}`} sx={{ overflowWrap: "anywhere" }}>
                      {r.product} — {r.period_start} to {r.period_end}
                    </Link>
                    <Typography variant="body2" color="text.secondary" sx={{ flexShrink: 0 }}>{r.status_display}</Typography>
                  </Box>
                ))
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
