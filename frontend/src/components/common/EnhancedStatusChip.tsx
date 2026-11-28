import { Chip } from "@mui/material";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ScheduleIcon from "@mui/icons-material/Schedule";
import ErrorIcon from "@mui/icons-material/Error";
import HourglassEmptyIcon from "@mui/icons-material/HourglassEmpty";
import { transitions } from "../../theme/motion";

/**
 * Enhanced Status Chip with Icons and Animations
 * Consistent styling across all modules
 */

export type StatusType =
  | "Draft"
  | "Pending Review"
  | "In Review"
  | "Approved"
  | "Rejected"
  | "Active"
  | "Inactive"
  | "Completed"
  | "Overdue"
  | "Open"
  | "Closed"
  | "In Progress";

interface EnhancedStatusChipProps {
  status: StatusType;
  size?: "small" | "medium";
  showIcon?: boolean;
}

export default function EnhancedStatusChip({
  status,
  size = "small",
  showIcon = true,
}: EnhancedStatusChipProps) {
  const statusConfig: Record<
    StatusType,
    { color: string; bgcolor: string; icon?: React.ReactNode }
  > = {
    Draft: {
      color: "#8C9398",
      bgcolor: "#24282A",
      icon: <HourglassEmptyIcon />,
    },
    "Pending Review": {
      color: "#E0A93B",
      bgcolor: "rgba(224, 169, 59, 0.16)",
      icon: <ScheduleIcon />,
    },
    "In Review": {
      color: "#7FB5D6",
      bgcolor: "rgba(127, 181, 214, 0.16)",
      icon: <ScheduleIcon />,
    },
    Approved: {
      color: "#12B886",
      bgcolor: "rgba(18, 184, 134, 0.16)",
      icon: <CheckCircleIcon />,
    },
    Rejected: {
      color: "#F0614F",
      bgcolor: "rgba(240, 97, 79, 0.16)",
      icon: <ErrorIcon />,
    },
    Active: {
      color: "#12B886",
      bgcolor: "rgba(18, 184, 134, 0.16)",
      icon: <CheckCircleIcon />,
    },
    Inactive: {
      color: "#8C9398",
      bgcolor: "#24282A",
    },
    Completed: {
      color: "#12B886",
      bgcolor: "rgba(18, 184, 134, 0.16)",
      icon: <CheckCircleIcon />,
    },
    Overdue: {
      color: "#F0614F",
      bgcolor: "rgba(240, 97, 79, 0.16)",
      icon: <ErrorIcon />,
    },
    Open: {
      color: "#7FB5D6",
      bgcolor: "rgba(127, 181, 214, 0.16)",
    },
    Closed: {
      color: "#8C9398",
      bgcolor: "#24282A",
    },
    "In Progress": {
      color: "#12B886",
      bgcolor: "rgba(18, 184, 134, 0.16)",
      icon: <ScheduleIcon />,
    },
  };

  const config = statusConfig[status];

  return (
    <Chip
      label={status}
      size={size}
      icon={showIcon && config.icon ? config.icon as any : undefined}
      sx={{
        fontWeight: 600,
        color: config.color,
        bgcolor: config.bgcolor,
        border: `1px solid ${config.color}20`,
        transition: transitions.chip.default,
        "& .MuiChip-icon": {
          color: config.color,
          fontSize: size === "small" ? 16 : 18,
        },
        "&:hover": {
          bgcolor: config.bgcolor,
          boxShadow: `0 0 0 3px ${config.color}15`,
        },
      }}
    />
  );
}
