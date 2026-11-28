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
          bgcolor: isDestructive ? "var(--q-red-soft)" : "var(--q-slab)",
          borderBottom: `2px solid ${isDestructive ? "var(--q-red)" : "var(--q-slab2)"}`,
        }}
      >
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
          <Box
            sx={{
              width: 40,
              height: 40,
              borderRadius: 2,
              bgcolor: isDestructive ? "var(--q-red-soft)" : "var(--q-em-soft)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            {isDestructive ? (
              <WarningAmberRoundedIcon sx={{ color: "var(--q-red)", fontSize: 20 }} />
            ) : (
              <InfoOutlinedIcon sx={{ color: "var(--q-em)", fontSize: 20 }} />
            )}
          </Box>
          <Box>
            <DialogTitle
              sx={{
                p: 0,
                fontWeight: 600,
                fontSize: "1.125rem",
                color: "var(--q-ink)",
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
            color: "var(--q-mute)",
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
          bgcolor: "var(--q-slab)",
          borderTop: "1px solid var(--q-edge)",
          gap: 1.5,
        }}
      >
        <Button
          variant="text"
          onClick={onClose}
          sx={{
            color: "var(--q-mute)",
            "&:hover": {
              bgcolor: "var(--q-slab2)",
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
            bgcolor: isDestructive ? "var(--q-red)" : "var(--q-em)",
            "&:hover": {
              bgcolor: isDestructive ? "var(--q-red)" : "var(--q-em)",
            },
          }}
        >
          {confirmText}
        </Button>
      </DialogActions>
    </Dialog>
  );
}