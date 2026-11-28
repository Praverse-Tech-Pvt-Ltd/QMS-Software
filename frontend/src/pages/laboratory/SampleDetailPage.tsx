import { useParams, useNavigate, Link as RouterLink } from "react-router-dom";
import { useState, useEffect } from "react";
import { useSnackbar } from "notistack";
import {
  Box, Typography, Chip, Button, CircularProgress, Alert,
  Card, CardContent, Tabs, Tab, Grid, Divider, IconButton, Tooltip,
  Table, TableBody, TableCell, TableHead, TableRow, TextField, Link,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import HistoryIcon from "@mui/icons-material/History";
import CheckIcon from "@mui/icons-material/Check";
import CloseIcon from "@mui/icons-material/Close";
import DownloadIcon from "@mui/icons-material/Download";
import { laboratoryService, formatSpecification, type Sample, type TestRequest, type TestResult } from "../../services/laboratory.service";
import WorkflowTimeline, { type WorkflowStep } from "../../components/common/WorkflowTimeline";
import ESignatureDialog from "../../components/common/ESignatureDialog";
import AuditTrailDrawer from "../../components/common/AuditTrailDrawer";
import AIRemarkField from "../../components/common/AIRemarkField";
import { Dialog, DialogTitle, DialogContent, DialogActions } from "@mui/material";
import { color as T } from "../../theme/tokens";
import { apiErrorMessage } from "../../utils/apiError";
import { isValidDecimal, decimalGreaterThan, DECIMAL_HELP } from "../../utils/decimal";

const STATUS_ORDER = ["received", "testing", "completed", "released", "rejected"];
const STATUS_LABELS: Record<string, string> = {
  received: "Received", testing: "Testing", completed: "Completed",
  released: "Released", rejected: "Rejected",
};
const STATUS_COLORS: Record<string, { bg: string; color: string }> = {
  received: { bg: T.accentSoft, color: T.accent },
  testing: { bg: T.warningSoft, color: T.warning },
  completed: { bg: T.infoSoft, color: T.info },
  released: { bg: T.successSoft, color: T.success },
  rejected: { bg: T.errorSoft, color: T.error },
};

const EMPTY_RESULT_FORM = { result_value: "", unit: "", specification_lower: "", specification_upper: "" };

/** Field-level errors for the result form; decimals are compared as exact strings. */
function validateResultForm(f: typeof EMPTY_RESULT_FORM) {
  const errors: Partial<Record<keyof typeof EMPTY_RESULT_FORM, string>> = {};
  if (!f.result_value.trim()) errors.result_value = "Result value is required";
  else if (!isValidDecimal(f.result_value)) errors.result_value = DECIMAL_HELP;
  if (!f.unit.trim()) errors.unit = "Unit is required";
  const lo = f.specification_lower.trim();
  const hi = f.specification_upper.trim();
  if (lo && !isValidDecimal(lo)) errors.specification_lower = DECIMAL_HELP;
  if (hi && !isValidDecimal(hi)) errors.specification_upper = DECIMAL_HELP;
  if (!errors.specification_lower && !errors.specification_upper && lo && hi && decimalGreaterThan(lo, hi)) {
    errors.specification_lower = "Lower limit must not exceed the upper limit";
  }
  return errors;
}

function buildSteps(record: Sample): WorkflowStep[] {
  const currentIdx = STATUS_ORDER.indexOf(record.status);
  return STATUS_ORDER.map((s, i) => ({
    status: s, label: STATUS_LABELS[s] || s,
    completed: i < currentIdx, current: i === currentIdx,
  }));
}

export default function SampleDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [sample, setSample] = useState<Sample | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState(0);
  const [esigOpen, setEsigOpen] = useState(false);
  const [pendingAction, setPendingAction] = useState<string | null>(null);
  const [transitioning, setTransitioning] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [coaGenerating, setCoaGenerating] = useState(false);
  const [coaError, setCoaError] = useState<string | null>(null);
  const [remarkDialogOpen, setRemarkDialogOpen] = useState(false);
  const [aiRemark, setAiRemark] = useState("");
  const [aiRemarkConfirmed, setAiRemarkConfirmed] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const [resultDialogTarget, setResultDialogTarget] = useState<TestRequest | null>(null);
  const [resultForm, setResultForm] = useState(EMPTY_RESULT_FORM);
  const [resultSubmitting, setResultSubmitting] = useState(false);
  const [resultError, setResultError] = useState<string | null>(null);
  const [oosBanner, setOosBanner] = useState<{ oosId: string | null } | null>(null);

  const load = async () => {
    if (!id) return;
    setLoading(true);
    try {
      // The sample payload already nests its test_requests (each with its result).
      setSample(await laboratoryService.getSample(id));
    } catch (e) { setError(apiErrorMessage(e, "Failed to load sample.")); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [id]);

  const handleTransition = (action: string) => {
    if (["released", "rejected"].includes(action)) {
      setPendingAction(action);
      setAiRemark("");
      setAiRemarkConfirmed(false);
      setRemarkDialogOpen(true);
    } else {
      doTransition(action);
    }
  };

  const doTransition = async (action: string, esigPassword?: string) => {
    if (!id || !sample) return;
    setTransitioning(true);
    try {
      await laboratoryService.transition(id, action, aiRemark || undefined, esigPassword);
      await load();
    } catch (e: unknown) { setError((e as Error).message || `${action} failed.`); }
    finally { setTransitioning(false); setEsigOpen(false); }
  };

  const openResultDialog = (target: TestRequest) => {
    setResultForm(EMPTY_RESULT_FORM);
    setResultError(null);
    setResultDialogTarget(target);
  };

  const handleSubmitResult = async () => {
    if (!id || !resultDialogTarget || Object.keys(resultErrors).length > 0) return;
    setResultSubmitting(true);
    setResultError(null);
    try {
      const response = await laboratoryService.enterResult(id, {
        test_request_id: resultDialogTarget.id,
        result_value: resultForm.result_value.trim(),
        unit: resultForm.unit.trim(),
        // Empty limits are omitted (null on the server), never defaulted to 0.
        ...(resultForm.specification_lower.trim() && { specification_lower: resultForm.specification_lower.trim() }),
        ...(resultForm.specification_upper.trim() && { specification_upper: resultForm.specification_upper.trim() }),
      });
      setResultDialogTarget(null);
      await load();
      if (response.oos_triggered) {
        setOosBanner({ oosId: response.oos_id });
      } else {
        enqueueSnackbar("Result recorded — Pass", { variant: "success" });
      }
    } catch (e) {
      setResultError(apiErrorMessage(e, "Failed to record result. Please check the values and try again."));
    } finally {
      setResultSubmitting(false);
    }
  };

  const handleGenerateCOA = async () => {
    if (!id || !sample) return;
    setCoaGenerating(true);
    setCoaError(null);
    try {
      const blob = await laboratoryService.generateCOA(id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `COA-${sample.sample_number}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setCoaError("COA generation failed. Ensure test results have been recorded.");
    } finally {
      setCoaGenerating(false);
    }
  };

  const resultErrors = validateResultForm(resultForm);

  if (loading) return <Box sx={{ p: 4, textAlign: "center" }}><CircularProgress /></Box>;
  if (error) return <Alert severity="error" sx={{ m: 3 }}>{error}</Alert>;
  if (!sample) return null;

  const tests: TestRequest[] = sample.test_requests;
  const statusStyle = STATUS_COLORS[sample.status] || { bg: T.canvas, color: T.textSecondary };
  const nextActions: Record<string, string[]> = {
    received: ["testing"], testing: ["completed"], completed: ["released", "rejected"],
  };
  const available = nextActions[sample.status] || [];

  const allResults: TestResult[] = tests.flatMap((t) => (t.result ? [t.result] : []));
  const failCount = allResults.filter((r) => r.pass_fail === "fail").length;
  const pendingTests = tests.filter((t) => !t.result);

  return (
    <Box>
      {coaError && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setCoaError(null)}>{coaError}</Alert>}
      {oosBanner && (
        <Alert severity="warning" sx={{ mb: 2 }} onClose={() => setOosBanner(null)}>
          Result is out of specification.{" "}
          {oosBanner.oosId
            ? <>An OOS investigation was created. <Link component={RouterLink} to={`/oos/${oosBanner.oosId}`}>View OOS record</Link></>
            : "No OOS investigation record was linked — check the OOS module."}
        </Alert>
      )}
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 3 }}>
        <IconButton onClick={() => navigate("/laboratory")}><ArrowBackIcon /></IconButton>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h5" fontWeight={600}>{sample.sample_number}</Typography>
          <Typography variant="body2" color="text.secondary">
            {sample.product} · {sample.sample_type_display} · Received: {sample.received_date}
          </Typography>
        </Box>
        <Chip label={sample.status_display} sx={{ bgcolor: statusStyle.bg, color: statusStyle.color, fontWeight: 600 }} />
        {failCount > 0 && <Chip label={`${failCount} FAIL`} sx={{ bgcolor: T.errorSoft, color: T.error, fontWeight: 600 }} />}
        <Tooltip title="Audit Trail"><IconButton onClick={() => setDrawerOpen(true)}><HistoryIcon /></IconButton></Tooltip>
        <Button variant="outlined" startIcon={<DownloadIcon />} onClick={handleGenerateCOA}
          disabled={coaGenerating || allResults.length === 0}>
          {coaGenerating ? "Generating..." : "Generate COA"}
        </Button>
        {available.map((action) => (
          <Button key={action} variant={["released", "completed"].includes(action) ? "contained" : "outlined"}
            onClick={() => handleTransition(action)} disabled={transitioning}
            sx={action === "released" ? { bgcolor: T.success, "&:hover": { bgcolor: T.success } }
              : action === "rejected" ? { color: T.error, borderColor: T.error }
              : { bgcolor: T.accent, "&:hover": { bgcolor: T.accentHover } }}>
            {action.charAt(0).toUpperCase() + action.slice(1)}
          </Button>
        ))}
      </Box>

      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: `1px solid ${T.border}` }}>
        <Tab label="Summary" />
        <Tab label={`Test Results (${allResults.length})`} />
        <Tab label="Workflow" />
      </Tabs>

      {tab === 0 && (
        <Grid container spacing={3}>
          <Grid size={{ xs: 12, md: 8 }}>
            <Card sx={{ borderRadius: 0 }}>
              <CardContent>
                <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>Sample Details</Typography>
                <Divider sx={{ mb: 2 }} />
                {[
                  { label: "Sample Number", value: sample.sample_number },
                  { label: "Product", value: sample.product },
                  { label: "Batch/Lot", value: sample.batch_lot },
                  { label: "Sample Type", value: sample.sample_type_display },
                  { label: "Received Date", value: sample.received_date },
                  { label: "Status", value: sample.status_display },
                  { label: "Test Requests", value: tests.length },
                ].map(({ label, value }) => (
                  <Box key={label} sx={{ display: "flex", mb: 1.5 }}>
                    <Typography variant="body2" color="text.secondary" sx={{ width: 160, flexShrink: 0 }}>{label}</Typography>
                    <Typography variant="body2" fontWeight={500} sx={{ minWidth: 0, overflowWrap: "anywhere" }}>{String(value) || "—"}</Typography>
                  </Box>
                ))}
              </CardContent>
            </Card>
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <Card sx={{ borderRadius: 0 }}>
              <CardContent>
                <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>Status</Typography>
                <WorkflowTimeline steps={buildSteps(sample)} />
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}

      {tab === 1 && (
        <>
          {pendingTests.length > 0 && (
            <Card sx={{ borderRadius: 0, mb: 3 }}>
              <CardContent>
                <Typography variant="subtitle1" fontWeight={600} sx={{ mb: 2 }}>
                  Pending Test Requests ({pendingTests.length})
                </Typography>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell sx={{ fontWeight: 600 }}>Test</TableCell>
                      <TableCell sx={{ fontWeight: 600 }}>Due Date</TableCell>
                      <TableCell sx={{ fontWeight: 600 }}>Status</TableCell>
                      <TableCell align="right" />
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {pendingTests.map((t) => (
                      <TableRow key={t.id} hover>
                        <TableCell>{t.test_name}</TableCell>
                        <TableCell>{t.due_date || "—"}</TableCell>
                        <TableCell>{t.status_display}</TableCell>
                        <TableCell align="right">
                          <Button size="small" variant="outlined" onClick={() => openResultDialog(t)}>
                            Enter Result
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          )}
        <Card sx={{ borderRadius: 0 }}>
          {allResults.length === 0 ? (
            <CardContent><Alert severity="info">No test results recorded yet.</Alert></CardContent>
          ) : (
            <Table>
              <TableHead>
                <TableRow sx={{ bgcolor: T.canvas }}>
                  <TableCell sx={{ fontWeight: 600 }}>Parameter</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}>Result</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}>Unit</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}>Specification</TableCell>
                  <TableCell sx={{ fontWeight: 600 }}>Pass/Fail</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {allResults.map((r) => (
                  <TableRow key={r.id} hover sx={{ bgcolor: r.pass_fail === "fail" ? T.errorSoft : "inherit" }}>
                    <TableCell>{r.parameter}</TableCell>
                    <TableCell sx={{ fontWeight: 500 }}>{r.result_value}</TableCell>
                    <TableCell>{r.unit || "—"}</TableCell>
                    <TableCell>{formatSpecification(r) ?? "—"}</TableCell>
                    <TableCell>
                      <Chip
                        label={r.pass_fail.toUpperCase()}
                        size="small"
                        icon={r.pass_fail === "pass" ? <CheckIcon sx={{ fontSize: 14 }} /> : <CloseIcon sx={{ fontSize: 14 }} />}
                        sx={{
                          bgcolor: r.pass_fail === "pass" ? T.successSoft : T.errorSoft,
                          color: r.pass_fail === "pass" ? T.success : T.error,
                          fontWeight: 600,
                        }}
                      />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Card>
        </>
      )}

      {tab === 2 && (
        <Card sx={{ borderRadius: 0 }}>
          <CardContent><WorkflowTimeline steps={buildSteps(sample)} /></CardContent>
        </Card>
      )}

      <Dialog open={remarkDialogOpen} onClose={() => setRemarkDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>
          {pendingAction === "released" ? "Release" : "Reject"} Remark — {sample.sample_number}
        </DialogTitle>
        <DialogContent>
          <AIRemarkField
            module="laboratory"
            recordId={sample.id}
            approverRole={pendingAction === "released" ? "batch_release_qa" : "batch_rejection_qa"}
            stage="release"
            value={aiRemark}
            onRemarkChange={setAiRemark}
            onConfirmChange={setAiRemarkConfirmed}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setRemarkDialogOpen(false)}>Cancel</Button>
          <Button
            variant="contained"
            disabled={!aiRemarkConfirmed}
            onClick={() => { setRemarkDialogOpen(false); setEsigOpen(true); }}
          >
            Continue to E-Signature
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!resultDialogTarget} onClose={() => setResultDialogTarget(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Enter Result — {resultDialogTarget?.test_name}</DialogTitle>
        <DialogContent sx={{ display: "flex", flexDirection: "column", gap: 2, pt: 1 }}>
          {resultError && <Alert severity="error">{resultError}</Alert>}
          <TextField label="Result Value" fullWidth required autoFocus
            slotProps={{ htmlInput: { inputMode: "decimal" } }}
            value={resultForm.result_value}
            error={!!resultForm.result_value && !!resultErrors.result_value}
            helperText={resultForm.result_value ? resultErrors.result_value : " "}
            onChange={(e) => setResultForm({ ...resultForm, result_value: e.target.value })} />
          <TextField label="Unit" fullWidth required
            value={resultForm.unit}
            error={!!resultForm.unit && !!resultErrors.unit}
            slotProps={{ htmlInput: { maxLength: 30 } }}
            onChange={(e) => setResultForm({ ...resultForm, unit: e.target.value })} />
          <Typography variant="caption" color="text.secondary">
            Specification limits (optional). Leave blank when the test has no limit; the server
            decides pass/fail from these limits. No approved specification list is available yet,
            so enter limits from the approved specification.
          </Typography>
          <Box sx={{ display: "flex", gap: 2 }}>
            <TextField label="Lower Specification Limit" fullWidth
              slotProps={{ htmlInput: { inputMode: "decimal" } }}
              value={resultForm.specification_lower}
              error={!!resultErrors.specification_lower}
              helperText={resultErrors.specification_lower ?? " "}
              onChange={(e) => setResultForm({ ...resultForm, specification_lower: e.target.value })} />
            <TextField label="Upper Specification Limit" fullWidth
              slotProps={{ htmlInput: { inputMode: "decimal" } }}
              value={resultForm.specification_upper}
              error={!!resultErrors.specification_upper}
              helperText={resultErrors.specification_upper ?? " "}
              onChange={(e) => setResultForm({ ...resultForm, specification_upper: e.target.value })} />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setResultDialogTarget(null)}>Cancel</Button>
          <Button variant="contained" onClick={handleSubmitResult}
            disabled={resultSubmitting || Object.keys(resultErrors).length > 0}>
            {resultSubmitting ? "Recording..." : "Record Result"}
          </Button>
        </DialogActions>
      </Dialog>

      <ESignatureDialog open={esigOpen}
        title={`${pendingAction === "released" ? "Release" : "Reject"} Sample ${sample.sample_number}`}
        meaning={aiRemark || `I confirm this ${pendingAction} decision`}
        onConfirm={async (pw) => { if (pendingAction) await doTransition(pendingAction, pw); }}
        onClose={() => { setEsigOpen(false); setPendingAction(null); }} />
      <AuditTrailDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)}
        title={`Audit Trail — ${sample.sample_number}`} entries={[]} />
    </Box>
  );
}
