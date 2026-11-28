import { createTheme, type Shadows } from "@mui/material/styles";
import { color, fontDisplay, fontFamily, fontMono, palette, radius, transition } from "./tokens";

declare module "@mui/material/styles" {
  interface Palette {
    subtle: string;
  }
  interface PaletteOptions {
    subtle?: string;
  }
  interface TypeBackground {
    subtle?: string;
  }
}

// Depth comes from light, not shadows: a 1px lit edge on top, darker toward the foot.
// Only floating layers (menus, popovers, dialogs) get a real shadow.
const floating = "0 12px 32px -8px rgba(0, 0, 0, 0.7), 0 0 0 1px rgba(236, 233, 225, 0.06)";
const shadows = ["none", ...Array(24).fill(floating)] as Shadows;

const hoverWash = "rgba(236, 233, 225, 0.05)";

export const theme = createTheme({
  palette: {
    mode: "dark",
    primary: { main: color.accent, dark: palette.emeraldDark, light: color.accentHover, contrastText: color.onAccent },
    secondary: { main: color.textSecondary, contrastText: palette.void },
    success: { main: color.success, light: color.successSoft, contrastText: color.onAccent },
    warning: { main: color.warning, light: color.warningSoft, contrastText: palette.void },
    error: { main: color.error, light: color.errorSoft, contrastText: palette.void },
    info: { main: color.info, light: color.infoSoft, contrastText: palette.void },
    background: { default: color.canvas, paper: color.surface, subtle: color.sidebar },
    text: { primary: color.ink, secondary: color.textSecondary, disabled: "#5E6569" },
    divider: color.border,
    action: {
      hover: hoverWash,
      selected: color.accentSoft,
      focus: "rgba(18, 184, 134, 0.18)",
      disabledBackground: palette.slab,
      disabled: "#5E6569",
    },
    grey: {
      50: palette.ivory,
      100: "#D9D6CE",
      200: palette.mute,
      300: palette.steel,
      400: "#6C7377",
      500: "#5E6569",
      600: "#454B4F",
      700: palette.edge,
      800: palette.slab,
      900: palette.obs,
    },
  },
  shape: { borderRadius: radius.control },
  shadows,
  typography: {
    fontFamily,
    htmlFontSize: 16,
    // Michroma is reserved for the wordmark, page titles and hero numbers.
    h1: { fontFamily: fontDisplay, fontSize: "1.875rem", fontWeight: 400, lineHeight: 1.15, letterSpacing: "0.02em" },
    h2: { fontFamily: fontDisplay, fontSize: "1.5rem", fontWeight: 400, lineHeight: 1.2, letterSpacing: "0.02em" },
    h3: { fontFamily: fontDisplay, fontSize: "1.25rem", fontWeight: 400, lineHeight: 1.25, letterSpacing: "0.02em" },
    h4: { fontFamily: fontDisplay, fontSize: "1.25rem", fontWeight: 400, lineHeight: 1.3, letterSpacing: "0.02em", color: color.ink },
    h5: { fontSize: "1.125rem", fontWeight: 600, lineHeight: 1.35, color: color.ink },
    h6: { fontSize: "1rem", fontWeight: 600, lineHeight: 1.4, color: color.ink },
    subtitle1: { fontSize: "0.875rem", fontWeight: 600, lineHeight: 1.45, color: color.ink },
    subtitle2: { fontSize: "0.8125rem", fontWeight: 600, lineHeight: 1.45, color: color.ink },
    body1: { fontSize: "0.875rem", lineHeight: 1.55, color: color.textSecondary },
    body2: { fontSize: "0.8125rem", lineHeight: 1.5, color: color.textSecondary },
    caption: { fontSize: "0.75rem", fontWeight: 500, lineHeight: 1.4, color: color.textMuted },
    overline: {
      fontFamily: fontMono,
      fontSize: "0.625rem",
      fontWeight: 500,
      lineHeight: 1.4,
      letterSpacing: "0.16em",
      color: color.textMuted,
    },
    button: { fontSize: "0.8125rem", fontWeight: 600, textTransform: "none", letterSpacing: "0.01em" },
  },
  transitions: {
    easing: {
      easeInOut: "cubic-bezier(0.65, 0, 0.35, 1)",
      easeOut: "cubic-bezier(0.25, 1, 0.5, 1)",
      easeIn: "cubic-bezier(0.5, 0, 0.75, 0)",
      sharp: "cubic-bezier(0.25, 1, 0.5, 1)",
    },
    duration: {
      shortest: 120,
      shorter: 150,
      short: 180,
      standard: 200,
      complex: 240,
      enteringScreen: 200,
      leavingScreen: 150,
    },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: {
          backgroundColor: color.canvas,
          color: color.ink,
          // One overhead light source: faint emerald glow from the top-right.
          backgroundImage: `radial-gradient(900px 420px at 85% -8%, rgba(18, 184, 134, 0.10), transparent 70%)`,
          backgroundRepeat: "no-repeat",
          backgroundAttachment: "fixed",
        },
        "*:focus-visible": { outline: `2px solid ${color.accent}`, outlineOffset: 2 },
        "::selection": { backgroundColor: "rgba(18, 184, 134, 0.35)", color: palette.ivory },
        "table, .MuiTableCell-root": { fontVariantNumeric: "tabular-nums" },
        // Dark scrollbars so native chrome does not flash light slabs.
        "*": { scrollbarColor: `${palette.edge} ${palette.obs}`, scrollbarWidth: "thin" },
        "@media (prefers-reduced-motion: reduce)": {
          "*, *::before, *::after": {
            animationDuration: "0.01ms !important",
            animationIterationCount: "1 !important",
            transitionDuration: "0.01ms !important",
            scrollBehavior: "auto !important",
          },
        },
      },
    },
    MuiButtonBase: { defaultProps: { disableRipple: true } },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: {
          borderRadius: radius.control,
          minHeight: 36,
          padding: "6px 16px",
          transition: transition(["background-color", "border-color", "color", "box-shadow"]),
          "&:focus-visible": { outline: `2px solid ${color.accent}`, outlineOffset: 2 },
        },
        sizeSmall: { minHeight: 30, padding: "4px 12px", fontSize: "0.75rem" },
        sizeLarge: { minHeight: 42, padding: "8px 20px", fontSize: "0.875rem" },
        contained: {
          "&:hover": { backgroundColor: color.accentHover, boxShadow: "0 0 18px rgba(18, 184, 134, 0.35)" },
          "&.Mui-disabled": { backgroundColor: palette.slab2, color: "#5E6569" },
        },
        containedInherit: { backgroundColor: palette.slab2, color: color.ink, "&:hover": { backgroundColor: palette.edge, boxShadow: "none" } },
        outlined: {
          borderColor: color.borderStrong,
          color: color.ink,
          backgroundColor: "transparent",
          "&:hover": { borderColor: palette.steel, backgroundColor: hoverWash },
        },
        outlinedPrimary: { color: color.accent, borderColor: "rgba(18, 184, 134, 0.5)", "&:hover": { borderColor: color.accent, backgroundColor: color.accentSoft } },
        text: { "&:hover": { backgroundColor: hoverWash } },
      },
    },
    MuiIconButton: {
      styleOverrides: {
        root: {
          borderRadius: radius.control,
          color: color.textSecondary,
          transition: transition(),
          "&:hover": { backgroundColor: hoverWash, color: color.ink },
        },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0 },
      styleOverrides: {
        root: { backgroundImage: "none", backgroundColor: color.surface },
        outlined: { borderColor: color.border },
        elevation0: { border: `1px solid ${color.border}` },
      },
    },
    MuiCard: {
      defaultProps: { elevation: 0 },
      styleOverrides: {
        root: {
          border: `1px solid ${color.border}`,
          borderRadius: radius.control,
          boxShadow: "none",
          // Lit top edge: the only "shadow" a slab gets.
          backgroundImage: "linear-gradient(180deg, rgba(236, 233, 225, 0.04) 0, transparent 2px)",
        },
      },
    },
    MuiCardContent: { styleOverrides: { root: { padding: 20, "&:last-child": { paddingBottom: 20 } } } },
    MuiMenu: { styleOverrides: { paper: { border: `1px solid ${color.border}`, backgroundColor: palette.slab } } },
    MuiPopover: { styleOverrides: { paper: { border: `1px solid ${color.border}`, backgroundColor: palette.slab } } },
    MuiMenuItem: {
      styleOverrides: {
        root: { fontSize: "0.8125rem", "&.Mui-selected": { backgroundColor: color.accentSoft }, "&:hover": { backgroundColor: hoverWash } },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: { border: `1px solid ${color.borderStrong}`, borderRadius: radius.control, backgroundColor: palette.slab },
      },
    },
    MuiBackdrop: { styleOverrides: { root: { backgroundColor: "rgba(5, 6, 6, 0.72)" } } },
    MuiDrawer: { styleOverrides: { paper: { backgroundColor: color.sidebar, borderColor: color.border, backgroundImage: "none" } } },
    MuiAppBar: {
      defaultProps: { elevation: 0, color: "inherit" },
      styleOverrides: {
        root: {
          backgroundColor: color.surface,
          backgroundImage: "linear-gradient(180deg, #1E2123, #16181A)",
          borderBottom: `1px solid ${color.border}`,
        },
      },
    },
    MuiTableContainer: { styleOverrides: { root: { backgroundColor: color.surface } } },
    MuiTableCell: {
      styleOverrides: {
        root: { borderBottom: `1px solid ${palette.edgeSoft}`, padding: "9px 12px", fontSize: "0.8125rem", color: color.textSecondary },
        head: {
          fontFamily: fontMono,
          fontSize: "0.625rem",
          fontWeight: 500,
          textTransform: "uppercase",
          letterSpacing: "0.14em",
          color: color.textMuted,
          backgroundColor: palette.slab,
          borderBottom: `1px solid ${color.border}`,
          whiteSpace: "nowrap",
        },
        sizeSmall: { padding: "6px 12px" },
      },
    },
    MuiTableRow: {
      styleOverrides: {
        root: {
          transition: transition(["background-color"]),
          "&.MuiTableRow-hover:hover": { backgroundColor: "rgba(18, 184, 134, 0.05)" },
          "&:last-child td": { borderBottom: 0 },
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: { borderRadius: radius.chip, fontWeight: 600, fontSize: "0.75rem", height: 24 },
        sizeSmall: { height: 22, fontSize: "0.6875rem" },
        label: { paddingLeft: 8, paddingRight: 8 },
        outlined: { borderColor: color.borderStrong },
        filled: { backgroundColor: palette.slab2 },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          backgroundColor: palette.slab,
          fontSize: "0.875rem",
          transition: transition(["border-color", "box-shadow"]),
          "& .MuiOutlinedInput-notchedOutline": { borderColor: color.border },
          "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: palette.steel },
          "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: color.accent, borderWidth: 1 },
          "&.Mui-focused": { boxShadow: "0 0 0 3px rgba(18, 184, 134, 0.18)" },
          "&.Mui-error .MuiOutlinedInput-notchedOutline": { borderColor: color.error },
        },
        input: { padding: "9px 12px" },
        inputSizeSmall: { padding: "6px 10px" },
      },
    },
    MuiInputLabel: {
      styleOverrides: {
        root: { fontSize: "0.875rem", color: color.textSecondary, "&.Mui-focused": { color: color.accent } },
        shrink: { fontWeight: 500 },
        // Re-centre labels for the denser input padding set on MuiOutlinedInput.
        outlined: {
          transform: "translate(12px, 9px) scale(1)",
          "&.MuiInputLabel-sizeSmall": { transform: "translate(10px, 6px) scale(1)" },
          "&.MuiInputLabel-shrink": { transform: "translate(12px, -9px) scale(0.75)" },
        },
      },
    },
    MuiFormHelperText: { styleOverrides: { root: { marginLeft: 0, fontSize: "0.75rem" } } },
    MuiTabs: {
      styleOverrides: {
        root: { minHeight: 40, borderBottom: `1px solid ${color.border}` },
        indicator: { height: 2, backgroundColor: color.accent, boxShadow: `0 0 12px ${color.accent}` },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: {
          minHeight: 40,
          padding: "8px 14px",
          fontSize: "0.8125rem",
          fontWeight: 500,
          color: color.textSecondary,
          "&.Mui-selected": { color: color.ink, fontWeight: 600 },
          "&:hover": { color: color.ink },
        },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: {
          backgroundColor: palette.slab2,
          color: color.ink,
          border: `1px solid ${color.borderStrong}`,
          fontSize: "0.75rem",
          fontWeight: 500,
          borderRadius: 2,
        },
      },
    },
    MuiLinearProgress: {
      styleOverrides: { root: { borderRadius: 0, backgroundColor: palette.slab2 }, bar: { borderRadius: 0 } },
    },
    MuiAlert: {
      styleOverrides: {
        root: { borderRadius: radius.control, fontSize: "0.8125rem", alignItems: "flex-start", border: `1px solid ${color.border}` },
        standardSuccess: { backgroundColor: color.successSoft, color: color.success, borderColor: "rgba(18, 184, 134, 0.4)" },
        standardWarning: { backgroundColor: color.warningSoft, color: color.warning, borderColor: "rgba(224, 169, 59, 0.4)" },
        standardError: { backgroundColor: color.errorSoft, color: color.error, borderColor: "rgba(240, 97, 79, 0.4)" },
        standardInfo: { backgroundColor: color.infoSoft, color: color.info, borderColor: "rgba(127, 181, 214, 0.4)" },
      },
    },
    MuiDivider: { styleOverrides: { root: { borderColor: color.border } } },
    MuiListItemButton: {
      styleOverrides: {
        root: {
          borderRadius: radius.control,
          transition: transition(),
          "&.Mui-selected": { backgroundColor: color.accentSoft, color: color.accent },
          "&.Mui-selected:hover": { backgroundColor: color.accentSoft },
        },
      },
    },
  },
});
