import { createTheme, type Shadows } from "@mui/material/styles";
import { color, fontDisplay, fontFamily, fontMono, modes, radius, transition, v, type Mode } from "./tokens";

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

/**
 * Builds the MUI theme for a mode.
 *
 * `palette` needs real colour values (MUI derives contrast text and states from them),
 * so it reads the raw per-mode values. Component overrides use the CSS-variable tokens,
 * which keeps one code path and lets pages that use `color.*` follow the mode too.
 */
export function buildTheme(mode: Mode) {
  const m = modes[mode];
  const dark = mode === "dark";

  // Depth comes from light, not shadows. Only floating layers get a real shadow.
  const shadows = ["none", ...Array(24).fill(v.shadowFloat)] as Shadows;

  return createTheme({
    palette: {
      mode,
      primary: { main: m.em, dark: m.emD, light: m.emL, contrastText: m.onAccent },
      secondary: { main: m.mute, contrastText: dark ? m.void : "#FFFFFF" },
      success: { main: m.emL, light: m.emSoft, contrastText: m.onAccent },
      warning: { main: m.amber, light: m.amberSoft, contrastText: dark ? m.void : "#FFFFFF" },
      error: { main: m.red, light: m.redSoft, contrastText: dark ? m.void : "#FFFFFF" },
      info: { main: m.info, light: m.infoSoft, contrastText: dark ? m.void : "#FFFFFF" },
      background: { default: m.void, paper: m.surface, subtle: m.sidebar },
      text: { primary: m.ink, secondary: m.mute, disabled: m.disabled },
      divider: m.edge,
      action: {
        hover: m.wash,
        selected: m.emSoft,
        focus: m.emSoft,
        disabledBackground: m.slab,
        disabled: m.disabled,
      },
      grey: {
        50: dark ? m.ink : m.surface,
        100: dark ? "#D9D6CE" : m.slab,
        200: dark ? m.mute : m.slab2,
        300: dark ? m.steel : m.edge,
        400: dark ? "#6C7377" : m.borderStrong,
        500: dark ? "#5E6569" : m.steel,
        600: dark ? "#454B4F" : m.mute,
        700: dark ? m.edge : "#3A3F43",
        800: dark ? m.slab : "#2A2E31",
        900: dark ? m.surface : m.ink,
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
            // Overhead light: emerald top-right; in light mode also a warm amber light bottom-left.
            backgroundImage: `radial-gradient(900px 420px at 85% -8%, ${v.glow1}, transparent 70%), radial-gradient(800px 480px at 0% 108%, ${v.glow2}, transparent 70%)`,
            backgroundRepeat: "no-repeat",
            backgroundAttachment: "fixed",
          },
          "*:focus-visible": { outline: `2px solid ${color.accent}`, outlineOffset: 2 },
          "::selection": { backgroundColor: v.emSoft, color: color.ink },
          "table, .MuiTableCell-root": { fontVariantNumeric: "tabular-nums" },
          "*": { scrollbarColor: `${v.edge} ${v.surface}`, scrollbarWidth: "thin" },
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
            "&:hover": { backgroundColor: dark ? m.emL : m.emD, boxShadow: `0 0 18px ${v.emSoft}` },
            "&.Mui-disabled": { backgroundColor: v.slab2, color: v.disabled },
          },
          containedInherit: { backgroundColor: v.slab2, color: color.ink, "&:hover": { backgroundColor: v.edge, boxShadow: "none" } },
          outlined: {
            borderColor: color.borderStrong,
            color: color.ink,
            backgroundColor: "transparent",
            "&:hover": { borderColor: v.steel, backgroundColor: v.wash },
          },
          outlinedPrimary: {
            color: dark ? m.em : m.emD,
            borderColor: dark ? "rgba(18, 184, 134, 0.5)" : "rgba(14, 155, 114, 0.55)",
            "&:hover": { borderColor: color.accent, backgroundColor: color.accentSoft },
          },
          text: { "&:hover": { backgroundColor: v.wash } },
        },
      },
      MuiIconButton: {
        styleOverrides: {
          root: {
            borderRadius: radius.control,
            color: color.textSecondary,
            transition: transition(),
            "&:hover": { backgroundColor: v.wash, color: color.ink },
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
            backgroundImage: `linear-gradient(180deg, ${v.lit} 0, transparent 2px)`,
          },
        },
      },
      MuiCardContent: { styleOverrides: { root: { padding: 20, "&:last-child": { paddingBottom: 20 } } } },
      MuiMenu: { styleOverrides: { paper: { border: `1px solid ${color.border}`, backgroundColor: v.slab } } },
      MuiPopover: { styleOverrides: { paper: { border: `1px solid ${color.border}`, backgroundColor: v.slab } } },
      MuiMenuItem: {
        styleOverrides: {
          root: { fontSize: "0.8125rem", "&.Mui-selected": { backgroundColor: color.accentSoft }, "&:hover": { backgroundColor: v.wash } },
        },
      },
      MuiDialog: {
        styleOverrides: {
          paper: { border: `1px solid ${color.borderStrong}`, borderRadius: radius.control, backgroundColor: dark ? v.slab : v.surface },
        },
      },
      MuiBackdrop: { styleOverrides: { root: { backgroundColor: v.scrim } } },
      MuiDrawer: { styleOverrides: { paper: { backgroundColor: color.sidebar, borderColor: color.border, backgroundImage: "none" } } },
      MuiAppBar: {
        defaultProps: { elevation: 0, color: "inherit" },
        styleOverrides: {
          root: {
            backgroundColor: color.surface,
            backgroundImage: `linear-gradient(180deg, ${v.hdrFrom}, ${v.hdrTo})`,
            borderBottom: `1px solid ${color.border}`,
          },
        },
      },
      MuiTableContainer: { styleOverrides: { root: { backgroundColor: color.surface } } },
      MuiTableCell: {
        styleOverrides: {
          root: { borderBottom: `1px solid ${v.edgeSoft}`, padding: "9px 12px", fontSize: "0.8125rem", color: color.textSecondary },
          head: {
            fontFamily: fontMono,
            fontSize: "0.625rem",
            fontWeight: 500,
            textTransform: "uppercase",
            letterSpacing: "0.14em",
            color: color.textMuted,
            backgroundColor: v.slab,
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
            "&.MuiTableRow-hover:hover": { backgroundColor: v.emSoft },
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
          // Only neutral chips get the slab fill; coloured chips keep their palette colour.
          filled: { "&.MuiChip-colorDefault": { backgroundColor: v.slab2 } },
        },
      },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            backgroundColor: v.slab,
            fontSize: "0.875rem",
            transition: transition(["border-color", "box-shadow"]),
            "& .MuiOutlinedInput-notchedOutline": { borderColor: color.border },
            "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: v.steel },
            "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: color.accent, borderWidth: 1 },
            "&.Mui-focused": { boxShadow: `0 0 0 3px ${v.emSoft}` },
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
          indicator: { height: 2, backgroundColor: color.accent, boxShadow: `0 0 12px ${v.emSoft}` },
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
            backgroundColor: dark ? v.slab2 : m.ink,
            color: dark ? color.ink : m.surface,
            border: `1px solid ${color.borderStrong}`,
            fontSize: "0.75rem",
            fontWeight: 500,
            borderRadius: 2,
          },
        },
      },
      MuiLinearProgress: {
        styleOverrides: { root: { borderRadius: 0, backgroundColor: v.slab2 }, bar: { borderRadius: 0 } },
      },
      MuiAlert: {
        styleOverrides: {
          root: { borderRadius: radius.control, fontSize: "0.8125rem", alignItems: "flex-start", border: `1px solid ${color.border}` },
          standardSuccess: { backgroundColor: color.successSoft, color: color.success, borderColor: v.emSoft },
          standardWarning: { backgroundColor: color.warningSoft, color: color.warning, borderColor: v.amberSoft },
          standardError: { backgroundColor: color.errorSoft, color: color.error, borderColor: v.redSoft },
          standardInfo: { backgroundColor: color.infoSoft, color: color.info, borderColor: v.infoSoft },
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
}

export const darkTheme = buildTheme("dark");
export const lightTheme = buildTheme("light");
/** Default export kept for older imports. */
export const theme = darkTheme;
