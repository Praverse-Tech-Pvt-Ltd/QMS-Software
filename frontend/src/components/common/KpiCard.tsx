import { Card, Typography, Box } from "@mui/material";
import TrendingUpOutlinedIcon from "@mui/icons-material/TrendingUpOutlined";
import TrendingDownOutlinedIcon from "@mui/icons-material/TrendingDownOutlined";

export default function KpiCard({
  label,
  value,
  trend,
  trendValue,
}: {
  label: string;
  value: number | string;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
}) {
  return (
    <Card
      elevation={2}
      sx={{
        p: 3,
        borderRadius: 3,
        border: "1px solid var(--q-edge)",
        transition: "all 0.2s ease",
        "&:hover": {
          boxShadow: "0 2px 6px -1px rgba(0, 0, 0, 0.1)",
          borderColor: "var(--q-edge)",
        },
      }}
    >
      <Box>
        {/* KPI Label */}
        <Typography
          variant="body2"
          sx={{
            color: "var(--q-steel)",
            fontWeight: 500,
            mb: 1,
            textTransform: "uppercase",
            fontSize: "0.75rem",
            letterSpacing: "0.05em",
          }}
        >
          {label}
        </Typography>

        {/* KPI Value */}
        <Typography
          variant="h4"
          sx={{
            fontWeight: 700,
            color: "var(--q-ink)",
            mb: 1,
          }}
        >
          {value}
        </Typography>

        {/* Optional trend indicator */}
        {trend && trendValue && (
          <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
            {trend === "up" && (
              <>
                <TrendingUpOutlinedIcon sx={{ fontSize: 16, color: "var(--q-em-l)" }} />
                <Typography variant="caption" sx={{ color: "var(--q-em-l)", fontWeight: 600 }}>
                  {trendValue}
                </Typography>
              </>
            )}
            {trend === "down" && (
              <>
                <TrendingDownOutlinedIcon sx={{ fontSize: 16, color: "var(--q-red)" }} />
                <Typography variant="caption" sx={{ color: "var(--q-red)", fontWeight: 600 }}>
                  {trendValue}
                </Typography>
              </>
            )}
            {trend === "neutral" && (
              <Typography variant="caption" sx={{ color: "var(--q-steel)", fontWeight: 600 }}>
                {trendValue}
              </Typography>
            )}
          </Box>
        )}
      </Box>
    </Card>
  );
}
