import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogContentText,
  DialogActions,
  Button,
  Box,
  
} from "@mui/material";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  message: string;
  onConfirm: () => void;
  onClose: () => void;
  confirmText?: string;
  isDestructive?: boolean;
}

export default function ConfirmDialog({
  open,
  title,
  message,
  onConfirm,
  onClose,
  confirmText = "Confirm",
  isDestructive = false,
}: ConfirmDialogProps) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="sm"
      fullWidth
      PaperProps={{
        elevation: 24,
        sx: {
          borderRadius: 4,
          overflow: "hidden",
        },
      }}
    >
      {/* Dialog Title */}
      <DialogTitle
        sx={{
          px: 3,
          py: 3,
          bgcolor: isDestructive ? "rgba(240, 97, 79, 0.16)" : "#1C1F21",
          borderBottom: `2px solid ${isDestructive ? "#F0614F" : "#24282A"}`,
        }}
      >
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
          <Box
            sx={{
              width: 40,
              height: 40,
              borderRadius: 2,
              bgcolor: isDestructive ? "rgba(240, 97, 79, 0.16)" : "rgba(18, 184, 134, 0.16)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            {isDestructive ? (
              <WarningAmberRoundedIcon sx={{ color: "#F0614F", fontSize: 20 }} />
            ) : (
              <InfoOutlinedIcon sx={{ color: "#12B886", fontSize: 20 }} />
            )}
          </Box>
          <Box>
            <DialogTitle
              sx={{
                p: 0,
                fontWeight: 600,
                fontSize: "1.125rem",
                color: "#ECE9E1",
              }}
            >
              {title}
            </DialogTitle>
          </Box>
        </Box>
      </DialogTitle>

      {/* Dialog Content */}
      <DialogContent sx={{ px: 3, py: 3 }}>
        <DialogContentText
          sx={{
            color: "#9EA5A9",
            lineHeight: 1.6,
            fontSize: "0.875rem",
          }}
        >
          {message}
        </DialogContentText>
      </DialogContent>

      {/* Dialog Actions */}
      <DialogActions
        sx={{
          px: 3,
          py: 2.5,
          bgcolor: "#1C1F21",
          borderTop: "1px solid #33383B",
          gap: 1.5,
        }}
      >
        <Button
          variant="text"
          onClick={onClose}
          sx={{
            color: "#9EA5A9",
            "&:hover": {
              bgcolor: "#24282A",
            },
          }}
        >
          Cancel
        </Button>
        <Button
          onClick={() => {
            onConfirm();
            onClose();
          }}
          variant="contained"
          color={isDestructive ? "error" : "primary"}
          autoFocus
          sx={{
            bgcolor: isDestructive ? "#F0614F" : "#12B886",
            "&:hover": {
              bgcolor: isDestructive ? "#F0614F" : "#12B886",
            },
          }}
        >
          {confirmText}
        </Button>
      </DialogActions>
    </Dialog>
  );
}