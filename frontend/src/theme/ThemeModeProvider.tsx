import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { GlobalStyles, ThemeProvider } from "@mui/material";
import { darkTheme, lightTheme } from "./theme";
import { cssVariables, modes, type Mode } from "./tokens";
import { ThemeModeContext } from "./themeModeContext";

const STORAGE_KEY = "qms-theme-mode";

function initialMode(): Mode {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* storage unavailable: fall through to the default */
  }
  return "dark";
}

/**
 * Owns the colour mode. Defines the `--q-*` CSS variables for the active mode (so every
 * component using the colour tokens follows it), swaps the MUI theme, and remembers the
 * choice. This is a display preference only; nothing security-related is stored.
 */
export function ThemeModeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<Mode>(initialMode);

  const setMode = useCallback((m: Mode) => {
    setModeState(m);
    try {
      localStorage.setItem(STORAGE_KEY, m);
    } catch {
      /* ignore */
    }
  }, []);
  const toggle = useCallback(() => setMode(mode === "dark" ? "light" : "dark"), [mode, setMode]);

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = mode;
    root.style.colorScheme = mode;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", modes[mode].void);
  }, [mode]);

  const value = useMemo(() => ({ mode, setMode, toggle }), [mode, setMode, toggle]);

  return (
    <ThemeModeContext.Provider value={value}>
      <GlobalStyles styles={`:root { ${cssVariables(mode)} }`} />
      <ThemeProvider theme={mode === "dark" ? darkTheme : lightTheme}>{children}</ThemeProvider>
    </ThemeModeContext.Provider>
  );
}
