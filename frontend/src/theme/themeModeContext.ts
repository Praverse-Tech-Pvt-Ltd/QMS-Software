import { createContext, useContext } from "react";
import type { Mode } from "./tokens";

export type ThemeModeCtx = { mode: Mode; setMode: (m: Mode) => void; toggle: () => void };

export const ThemeModeContext = createContext<ThemeModeCtx>({ mode: "dark", setMode: () => {}, toggle: () => {} });

export const useThemeMode = () => useContext(ThemeModeContext);
