import { Chip } from "@mui/material";
import type { QmsStatus } from "../../services/permission.service";
import { transitions } from "../../theme/motion";

const getStatusStyle = (status: QmsStatus) => {
  const styles: Record<QmsStatus, { bgcolor: string; color: string; borderColor: string }> = {
    Draft: {
      bgcolor: "#24282A",
      color: "#9EA5A9",
      borderColor: "#33383B",
    },
    "In Review": {
      bgcolor: "rgba(224, 169, 59, 0.16)",
      color: "#E0A93B",
      borderColor: "rgba(224, 169, 59, 0.16)",
    },
    Approved: {
      bgcolor: "rgba(18, 184, 134, 0.16)",
      color: "#7FF0C8",
      borderColor: "#12B886",
    },
    Effective: {
      bgcolor: "rgba(18, 184, 134, 0.16)",
      color: "#7FF0C8",
      borderColor: "#12B886",
    },
    Closed: {
      bgcolor: "#24282A",
      color: "#ECE9E1",
      borderColor: "#33383B",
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
