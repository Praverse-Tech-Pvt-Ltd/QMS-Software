import { Chip } from "@mui/material";

export type SeverityLevel = "critical" | "major" | "minor" | "observation";

interface SeverityBadgeProps {
  severity: SeverityLevel;
  size?: "small" | "medium";
}

const COLORS: Record<SeverityLevel, { bg: string; text: string }> = {
  critical:    { bg: "var(--q-red)", text: "var(--q-surface)" },
  major:       { bg: "var(--q-amber)", text: "var(--q-surface)" },
  minor:       { bg: "var(--q-amber)", text: "var(--q-slab)" },
  observation: { bg: "var(--q-steel)", text: "var(--q-surface)" },
};

export default function SeverityBadge({ severity, size = "small" }: SeverityBadgeProps) {
  const { bg, text } = COLORS[severity] || { bg: "var(--q-steel)", text: "var(--q-surface)" };
  return (
    <Chip
      label={severity.toUpperCase()}
      size={size}
      sx={{
        // `&&&` outranks the theme's neutral-chip fill (`.MuiChip-filled.MuiChip-colorDefault`), which would
        // otherwise paint every severity badge the same dark slab colour with unreadable text.
        "&&&": { backgroundColor: bg, color: text },
        fontWeight: 600,
        fontSize: size === "small" ? "0.65rem" : "0.75rem",
        letterSpacing: "0.03em",
      }}
    />
  );
}
