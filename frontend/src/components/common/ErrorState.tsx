import { Box, Button, Typography } from "@mui/material";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";

interface ErrorStateProps {
  title?: string;
  subtitle?: string;
  onRetry?: () => void;
}

export default function ErrorState({
  title = "Something went wrong",
  subtitle = "We couldn't load the data. Please check your connection and try again.",
  onRetry,
}: ErrorStateProps) {
  return (
    <Box
      sx={{
        textAlign: "center",
        py: 8,
        px: 3,
      }}
    >
      {/* Error Icon */}
      <Box
        sx={{
          width: 80,
          height: 80,
          borderRadius: 4,
          bgcolor: "rgba(240, 97, 79, 0.16)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          mx: "auto",
          mb: 3,
        }}
      >
        <ErrorOutlineIcon sx={{ fontSize: 40, color: "#F0614F" }} />
      </Box>

      {/* Error Title */}
      <Typography
        variant="h6"
        sx={{
          fontWeight: 600,
          color: "#ECE9E1",
          mb: 1,
        }}
      >
        {title}
      </Typography>

      {/* Error Description */}
      <Typography
        variant="body2"
        sx={{
          color: "#9EA5A9",
          maxWidth: 480,
          mx: "auto",
          mb: 3,
          lineHeight: 1.6,
        }}
      >
        {subtitle}
      </Typography>

      {/* Retry Button */}
      {onRetry && (
        <Button
          variant="contained"
          onClick={onRetry}
          sx={{
            bgcolor: "#12B886",
            "&:hover": {
              bgcolor: "#12B886",
            },
          }}
        >
          Try Again
        </Button>
      )}
    </Box>
  );
}