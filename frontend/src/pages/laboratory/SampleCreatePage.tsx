import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useSnackbar } from "notistack";
import {
  Alert, Autocomplete, Box, Button, Card, CardContent, CircularProgress, IconButton,
  MenuItem, TextField, Typography,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { laboratoryService, SAMPLE_TYPE_OPTIONS, type SampleType } from "../../services/laboratory.service";
import { useProductOptions } from "../../hooks/useProductOptions";
import { apiErrorMessage } from "../../utils/apiError";
import { color as T } from "../../theme/tokens";

const today = () => new Date().toISOString().slice(0, 10);

export default function SampleCreatePage() {
  const navigate = useNavigate();
  const { enqueueSnackbar } = useSnackbar();
  const { options: productOptions, loading: productsLoading } = useProductOptions();

  const [product, setProduct] = useState("");
  const [batchLot, setBatchLot] = useState("");
  const [sampleType, setSampleType] = useState<SampleType | "">("");
  const [receivedDate, setReceivedDate] = useState(today());
  const [touched, setTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const missing = {
    product: !product.trim(),
    batchLot: !batchLot.trim(),
    sampleType: !sampleType,
    receivedDate: !receivedDate,
  };
  const invalid = Object.values(missing).some(Boolean);

  const handleSubmit = async () => {
    setTouched(true);
    if (invalid || !sampleType) return;
    setSubmitting(true);
    setError(null);
    try {
      const sample = await laboratoryService.createSample({
        product: product.trim(),
        batch_lot: batchLot.trim(),
        sample_type: sampleType,
        received_date: receivedDate,
      });
      enqueueSnackbar(`Sample ${sample.sample_number} created`, { variant: "success" });
      navigate(`/laboratory/samples/${sample.id}`);
    } catch (e) {
      setError(apiErrorMessage(e, "Failed to create sample."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 3 }}>
        <IconButton onClick={() => navigate("/laboratory")} aria-label="Back to laboratory"><ArrowBackIcon /></IconButton>
        <Typography variant="h5" fontWeight={600}>New Sample</Typography>
      </Box>
      <Card sx={{ borderRadius: 0, maxWidth: 560 }}>
        <CardContent>
          <Box component="form" noValidate onSubmit={(e) => { e.preventDefault(); handleSubmit(); }}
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
                  error={touched && missing.product}
                  helperText={touched && missing.product ? "Product is required" : "Pick an existing product or type a new name"} />
              )}
            />
            <TextField label="Batch/Lot" required value={batchLot} onChange={(e) => setBatchLot(e.target.value)}
              error={touched && missing.batchLot} helperText={touched && missing.batchLot ? "Batch/Lot is required" : " "}
              slotProps={{ htmlInput: { maxLength: 100 } }} />
            <TextField select label="Sample Type" required value={sampleType}
              onChange={(e) => setSampleType(e.target.value as SampleType)}
              error={touched && missing.sampleType} helperText={touched && missing.sampleType ? "Sample type is required" : " "}>
              {SAMPLE_TYPE_OPTIONS.map((o) => <MenuItem key={o.value} value={o.value}>{o.label}</MenuItem>)}
            </TextField>
            <TextField label="Received Date" type="date" required value={receivedDate}
              onChange={(e) => setReceivedDate(e.target.value)}
              error={touched && missing.receivedDate} helperText={touched && missing.receivedDate ? "Received date is required" : "The logged-in user is recorded as receiver"}
              slotProps={{ inputLabel: { shrink: true } }} />
            <Box sx={{ display: "flex", gap: 1 }}>
              <Button type="submit" variant="contained" disabled={submitting}
                startIcon={submitting ? <CircularProgress size={16} color="inherit" /> : undefined}
                sx={{ bgcolor: T.accent, "&:hover": { bgcolor: T.accentHover } }}>
                {submitting ? "Creating..." : "Create Sample"}
              </Button>
              <Button onClick={() => navigate("/laboratory")} disabled={submitting}>Cancel</Button>
            </Box>
          </Box>
        </CardContent>
      </Card>
    </Box>
  );
}
