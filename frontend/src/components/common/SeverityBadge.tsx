import { Chip } from "@mui/material";

export type SeverityLevel = "critical" | "major" | "minor" | "observation";

interface SeverityBadgeProps {
  severity: SeverityLevel;
  size?: "small" | "medium";
}

const COLORS: Record<SeverityLevel, { bg: string; text: string }> = {
  critical:    { bg: "#F0614F", text: "#141617" },
  major:       { bg: "#E0A93B", text: "#141617" },
  minor:       { bg: "#E0A93B", text: "#1C1F21" },
  observation: { bg: "#8C9398", text: "#141617" },
};

export default function SeverityBadge({ severity, size = "small" }: SeverityBadgeProps) {
  const { bg, text } = COLORS[severity] || { bg: "#8C9398", text: "#141617" };
  return (
    <Chip
      label={severity.toUpperCase()}
      size={size}
      sx={{
        backgroundColor: bg,
        color: text,
        fontWeight: 600,
        fontSize: size === "small" ? "0.65rem" : "0.75rem",
        letterSpacing: "0.03em",
      }}
    />
  );
}
