import { Chip } from "@mui/material";

type RiskLevel = "Low" | "Medium" | "High" | "Critical";

const STYLES: Record<RiskLevel, { bgcolor: string; color: string; border: string }> = {
  Low: { bgcolor: "var(--q-em-soft)", color: "var(--q-em-l)", border: "var(--q-em)" },
  Medium: { bgcolor: "var(--q-amber-soft)", color: "var(--q-amber)", border: "var(--q-amber-soft)" },
  High: { bgcolor: "var(--q-amber-soft)", color: "var(--q-amber)", border: "var(--q-red-soft)" },
  Critical: { bgcolor: "var(--q-red-soft)", color: "var(--q-red)", border: "var(--q-red)" },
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
