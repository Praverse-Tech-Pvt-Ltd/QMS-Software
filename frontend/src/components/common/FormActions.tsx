import { Box, Button, CircularProgress } from "@mui/material";
import SaveOutlinedIcon from "@mui/icons-material/SaveOutlined";
import SendOutlinedIcon from "@mui/icons-material/SendOutlined";
import { transitions, shadows } from "../../theme/motion";

interface FormActionsProps {
  onCancel?: () => void;
  onSaveDraft?: () => void;
  onSubmit?: () => void; // ✅ Added explicit onSubmit prop
  isSubmitting?: boolean;
  labels?: {
    cancel?: string;
    draft?: string;
    submit?: string;
  };
}

export default function FormActions({
  onCancel,
  onSaveDraft,
  onSubmit, // ✅ Destructure onSubmit
  isSubmitting = false,
  labels = { cancel: "Cancel", draft: "Save Draft", submit: "Submit for Review" },
}: FormActionsProps) {
  return (
    <Box
      sx={{
        display: "flex",
        gap: 1.5,
        justifyContent: "flex-end",
        pt: 3,
        mt: 3,
        borderTop: "1px solid #33383B",
      }}
    >
      {/* Cancel Button */}
      {onCancel && (
        <Button
          variant="text"
          size="large"
          type="button"
          onClick={onCancel}
          disabled={isSubmitting}
          sx={{
            px: 3,
            color: "#9EA5A9",
            transition: transitions.button.default,
            "&:hover": { bgcolor: "#24282A", transform: "translateY(-1px)" },
            "&:active": { transform: "translateY(0)", transition: transitions.button.press },
          }}
        >
          {labels.cancel}
        </Button>
      )}

      {/* Draft Button */}
      {onSaveDraft && (
        <Button
          variant="outlined"
          size="large"
          type="button"
          onClick={onSaveDraft}
          disabled={isSubmitting}
          startIcon={<SaveOutlinedIcon />}
          sx={{
            px: 3,
            borderColor: "#33383B",
            color: "#ECE9E1",
            transition: transitions.button.default,
            "&:hover": {
              borderColor: "#8C9398",
              bgcolor: "#1C1F21",
              transform: "translateY(-1px)",
              boxShadow: shadows.subtle,
            },
            "&:active": { transform: "translateY(0)", transition: transitions.button.press },
          }}
        >
          {labels.draft}
        </Button>
      )}

      {/* Submit Button */}
      <Button
        variant="contained"
        size="large"
        // ✅ If onSubmit is passed, use it. Otherwise, act as a standard form submit button.
        type={onSubmit ? "button" : "submit"} 
        onClick={onSubmit}
        disabled={isSubmitting}
        endIcon={
          isSubmitting ? (
            <CircularProgress size={20} color="inherit" />
          ) : (
            <SendOutlinedIcon />
          )
        }
        sx={{
          px: 3,
          bgcolor: "#12B886",
          boxShadow: shadows.subtle,
          transition: transitions.button.default,
          "&:hover": {
            bgcolor: "#12B886",
            boxShadow: shadows.card,
            transform: "translateY(-1px)",
          },
          "&:active": { transform: "translateY(0)", transition: transitions.button.press },
          "&:disabled": { bgcolor: "#24282A" },
        }}
      >
        {isSubmitting ? "Processing..." : labels.submit}
      </Button>
    </Box>
  );
}