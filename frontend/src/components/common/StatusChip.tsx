import { Chip } from "@mui/material";
import type { QmsStatus } from "../../services/permission.service";
import { transitions } from "../../theme/motion";

const getStatusStyle = (status: QmsStatus) => {
  const styles: Record<QmsStatus, { bgcolor: string; color: string; borderColor: string }> = {
    Draft: {
      bgcolor: "var(--q-slab2)",
      color: "var(--q-mute)",
      borderColor: "var(--q-edge)",
    },
    "In Review": {
      bgcolor: "var(--q-amber-soft)",
      color: "var(--q-amber)",
      borderColor: "var(--q-amber-soft)",
    },
    Approved: {
      bgcolor: "var(--q-em-soft)",
      color: "var(--q-em-l)",
      borderColor: "var(--q-em)",
    },
    Effective: {
      bgcolor: "var(--q-em-soft)",
      color: "var(--q-em-l)",
      borderColor: "var(--q-em)",
    },
    Closed: {
      bgcolor: "var(--q-slab2)",
      color: "var(--q-ink)",
      borderColor: "var(--q-edge)",
    },
  };
  return styles[status] || styles.Draft;
};

export default function StatusChip({ status }: { status: QmsStatus }) {
  const style = getStatusStyle(status);

  return (
    <Chip
      label={status}
      size="small"
      sx={{
        ...style,
        fontWeight: 600,
        fontSize: "0.75rem",
        height: 24,
        px: 1,
        border: "1px solid",
        letterSpacing: "0.02em",
        transition: transitions.status.change,
        "& .MuiChip-label": {
          px: 1,
        },
      }}
    />
  );
}
