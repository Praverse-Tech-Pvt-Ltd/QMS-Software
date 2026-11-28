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
      color: "var(--q-steel)",
      bgcolor: "var(--q-slab2)",
      icon: <HourglassEmptyIcon />,
    },
    "Pending Review": {
      color: "var(--q-amber)",
      bgcolor: "var(--q-amber-soft)",
      icon: <ScheduleIcon />,
    },
    "In Review": {
      color: "var(--q-info)",
      bgcolor: "var(--q-info-soft)",
      icon: <ScheduleIcon />,
    },
    Approved: {
      color: "var(--q-em)",
      bgcolor: "var(--q-em-soft)",
      icon: <CheckCircleIcon />,
    },
    Rejected: {
      color: "var(--q-red)",
      bgcolor: "var(--q-red-soft)",
      icon: <ErrorIcon />,
    },
    Active: {
      color: "var(--q-em)",
      bgcolor: "var(--q-em-soft)",
      icon: <CheckCircleIcon />,
    },
    Inactive: {
      color: "var(--q-steel)",
      bgcolor: "var(--q-slab2)",
    },
    Completed: {
      color: "var(--q-em)",
      bgcolor: "var(--q-em-soft)",
      icon: <CheckCircleIcon />,
    },
    Overdue: {
      color: "var(--q-red)",
      bgcolor: "var(--q-red-soft)",
      icon: <ErrorIcon />,
    },
    Open: {
      color: "var(--q-info)",
      bgcolor: "var(--q-info-soft)",
    },
    Closed: {
      color: "var(--q-steel)",
      bgcolor: "var(--q-slab2)",
    },
    "In Progress": {
      color: "var(--q-em)",
      bgcolor: "var(--q-em-soft)",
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
