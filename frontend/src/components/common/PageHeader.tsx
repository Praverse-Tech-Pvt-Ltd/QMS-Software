import { Box, Button, Typography, Breadcrumbs, Link } from "@mui/material";
import ArrowBackOutlinedIcon from "@mui/icons-material/ArrowBackOutlined";
import { useNavigate } from "react-router-dom";

export default function PageHeader({
  title,
  subtitle,
  showBack,
  actions,
  breadcrumbs,
}: {
  title: string;
  subtitle?: string;
  showBack?: boolean;
  actions?: React.ReactNode;
  breadcrumbs?: Array<{ label: string; path?: string }>;
}) {
  const navigate = useNavigate();

  return (
    <Box sx={{ mb: 4 }}>
      {/* Breadcrumbs */}
      {breadcrumbs && breadcrumbs.length > 0 && (
        <Breadcrumbs sx={{ mb: 1.5 }}>
          {breadcrumbs.map((crumb, index) => (
            crumb.path ? (
              <Link
                key={index}
                onClick={() => navigate(crumb.path!)}
                sx={{
                  fontSize: "0.813rem",
                  color: "#8C9398",
                  textDecoration: "none",
                  cursor: "pointer",
                  "&:hover": { color: "#12B886" },
                }}
              >
                {crumb.label}
              </Link>
            ) : (
              <Typography
                key={index}
                sx={{
                  fontSize: "0.813rem",
                  color: "#ECE9E1",
                  fontWeight: 500,
                }}
              >
                {crumb.label}
              </Typography>
            )
          ))}
        </Breadcrumbs>
      )}

      {/* Title Row */}
      <Box
        sx={{
          display: "flex",
          alignItems: { xs: "flex-start", sm: "center" },
          justifyContent: "space-between",
          flexDirection: { xs: "column", sm: "row" },
          gap: 2,
        }}
      >
        <Box>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
            {showBack && (
              <Button
                variant="text"
                onClick={() => navigate(-1)}
                startIcon={<ArrowBackOutlinedIcon />}
                sx={{
                  minWidth: "auto",
                  px: 1,
                  color: "#9EA5A9",
                  "&:hover": {
                    bgcolor: "#24282A",
                    color: "#12B886",
                  },
                }}
              >
                Back
              </Button>
            )}

            <Typography
              variant="h4"
              sx={{
                fontWeight: 400,
                color: "#ECE9E1",
              }}
            >
              {title}
            </Typography>
          </Box>

          {subtitle && (
            <Typography
              variant="body2"
              sx={{
                color: "#8C9398",
                mt: 1,
                maxWidth: "800px",
              }}
            >
              {subtitle}
            </Typography>
          )}
        </Box>

        {actions && (
          <Box sx={{ display: "flex", gap: 1.5 }}>
            {actions}
          </Box>
        )}
      </Box>
    </Box>
  );
}
