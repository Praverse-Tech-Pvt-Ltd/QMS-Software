import { IconButton, Tooltip } from "@mui/material";
import DarkModeOutlinedIcon from "@mui/icons-material/DarkModeOutlined";
import LightModeOutlinedIcon from "@mui/icons-material/LightModeOutlined";
import { useThemeMode } from "../../theme/themeModeContext";
import { color } from "../../theme/tokens";

/** Switches between the Obsidian (dark) and cream (light) colour modes. */
export default function DarkModeToggle() {
  const { mode, toggle } = useThemeMode();
  const isDark = mode === "dark";

  return (
    <Tooltip title={isDark ? "Switch to cream light mode" : "Switch to Obsidian dark mode"}>
      <IconButton onClick={toggle} aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"} aria-pressed={!isDark}>
        {isDark ? (
          <LightModeOutlinedIcon sx={{ fontSize: 20, color: color.warning }} />
        ) : (
          <DarkModeOutlinedIcon sx={{ fontSize: 20 }} />
        )}
      </IconButton>
    </Tooltip>
  );
}
