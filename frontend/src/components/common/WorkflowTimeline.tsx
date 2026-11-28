import {
  Box,
  Typography,
  Stepper,
  Step,
  StepLabel,
  StepContent,
  Chip,
} from "@mui/material";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import RadioButtonUncheckedIcon from "@mui/icons-material/RadioButtonUnchecked";

export interface WorkflowStep {
  status: string;
  label: string;
  user?: string;
  timestamp?: string;
  reason?: string;
  completed: boolean;
  current: boolean;
}

interface WorkflowTimelineProps {
  steps: WorkflowStep[];
  orientation?: "horizontal" | "vertical";
}

export default function WorkflowTimeline({
  steps,
  orientation = "vertical",
}: WorkflowTimelineProps) {
  const activeStep = steps.findIndex((s) => s.current);

  return (
    <Box sx={{ py: 1 }}>
      <Stepper activeStep={activeStep} orientation={orientation} nonLinear>
        {steps.map((step) => (
          <Step key={step.status} completed={step.completed}>
            <StepLabel
              StepIconComponent={() =>
                step.completed ? (
                  <CheckCircleIcon sx={{ color: "#12B886", fontSize: 22 }} />
                ) : step.current ? (
                  <RadioButtonUncheckedIcon sx={{ color: "#12B886", fontSize: 22 }} />
                ) : (
                  <RadioButtonUncheckedIcon sx={{ color: "#9EA5A9", fontSize: 22 }} />
                )
              }
            >
              <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                <Typography
                  variant="body2"
                  fontWeight={step.current ? 700 : 500}
                  color={step.current ? "#12B886" : step.completed ? "#12B886" : "#8C9398"}
                >
                  {step.label}
                </Typography>
                {step.current && (
                  <Chip
                    label="Current"
                    size="small"
                    sx={{
                      height: 18,
                      bgcolor: "rgba(18, 184, 134, 0.16)",
                      color: "#12B886",
                      fontSize: "0.65rem",
                      fontWeight: 700,
                    }}
                  />
                )}
              </Box>
            </StepLabel>
            {orientation === "vertical" && (step.completed || step.current) && (
              <StepContent>
                <Box sx={{ pb: 1 }}>
                  {step.user && (
                    <Typography variant="caption" color="text.secondary" display="block">
                      By: <strong>{step.user}</strong>
                    </Typography>
                  )}
                  {step.timestamp && (
                    <Typography variant="caption" color="text.secondary" display="block">
                      {new Date(step.timestamp).toLocaleString()}
                    </Typography>
                  )}
                  {step.reason && (
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      display="block"
                      sx={{
                        mt: 0.5,
                        fontStyle: "italic",
                        borderLeft: "2px solid #33383B",
                        pl: 1,
                      }}
                    >
                      "{step.reason}"
                    </Typography>
                  )}
                </Box>
              </StepContent>
            )}
          </Step>
        ))}
      </Stepper>
    </Box>
  );
}
