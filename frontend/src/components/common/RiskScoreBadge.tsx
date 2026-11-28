import { Chip } from "@mui/material";

type RiskLevel = "Low" | "Medium" | "High" | "Critical";

const STYLES: Record<RiskLevel, { bgcolor: string; color: string; border: string }> = {
  Low: { bgcolor: "rgba(18, 184, 134, 0.16)", color: "#7FF0C8", border: "#12B886" },
  Medium: { bgcolor: "rgba(224, 169, 59, 0.16)", color: "#E0A93B", border: "rgba(224, 169, 59, 0.16)" },
  High: { bgcolor: "rgba(224, 169, 59, 0.16)", color: "#E0A93B", border: "rgba(240, 97, 79, 0.16)" },
  Critical: { bgcolor: "rgba(240, 97, 79, 0.16)", color: "#F0614F", border: "#F0614F" },
};

interface RiskScoreBadgeProps {
  level: RiskLevel | string;
  score?: number;
  size?: "small" | "medium";
}

export default function RiskScoreBadge({ level, score, size = "small" }: RiskScoreBadgeProps) {
  const style = STYLES[level as RiskLevel] || STYLES.Medium;
  const label = score !== undefined ? `${level} (RPN: ${score})` : level;

  return (
    <Chip
      label={label}
      size={size}
      sx={{
        bgcolor: style.bgcolor,
        color: style.color,
        border: `1px solid ${style.border}`,
        fontWeight: 700,
        fontSize: "0.72rem",
        height: size === "small" ? 22 : 28,
      }}
    />
  );
}
