// Design tokens: "Obsidian Technology" (Design 3 from the NexGen design review).
// Dark-first graphite slabs, ivory text, one emerald "verified" accent.
// Shipped as hex because MUI's colour helpers cannot parse OKLCH.
//
// Property names are kept from the previous light theme so every file that
// does `import { color as T }` picks up the new look without edits.

export const palette = {
  void: "#0B0C0D",
  obs: "#141617",
  slab: "#1C1F21",
  slab2: "#24282A",
  edge: "#33383B",
  edgeSoft: "#26292B",
  steel: "#8C9398",
  ivory: "#ECE9E1",
  mute: "#9EA5A9",
  emerald: "#12B886",
  emeraldDark: "#0B7A59",
  emeraldLight: "#7FF0C8",
  amber: "#E0A93B",
  red: "#F0614F",
} as const;

export const color = {
  canvas: palette.void, // page background
  surface: palette.obs, // slabs / cards
  sidebar: "#101213", // nav rail, one step below the slab
  border: palette.edge,
  borderStrong: "#454B4F",

  ink: palette.ivory, // primary text (ivory, not white: cuts glare)
  textSecondary: palette.mute,
  textMuted: palette.steel,

  accent: palette.emerald,
  accentHover: palette.emeraldLight,
  accentSoft: "rgba(18, 184, 134, 0.14)",

  success: palette.emeraldLight,
  successSoft: "rgba(18, 184, 134, 0.16)",
  warning: palette.amber,
  warningSoft: "rgba(224, 169, 59, 0.16)",
  error: palette.red,
  errorSoft: "rgba(240, 97, 79, 0.16)",
  info: "#7FB5D6",
  infoSoft: "rgba(127, 181, 214, 0.16)",

  // Text on top of the emerald accent
  onAccent: "#06261C",
} as const;

export const fontFamily = '"Inter Tight", "Segoe UI", system-ui, -apple-system, sans-serif';
export const fontDisplay = '"Michroma", "Inter Tight", sans-serif';
export const fontMono = '"JetBrains Mono", ui-monospace, "Cascadia Mono", Consolas, monospace';

// Machined, not rounded: controls have almost no radius; chamfers are used on key tiles.
export const radius = { control: 2, chip: 2 } as const;

// 45° chamfer (top-left and bottom-right) as used on Design 3 icon tiles and avatars.
export const chamfer = (px = 8) =>
  `polygon(${px}px 0, 100% 0, 100% calc(100% - ${px}px), calc(100% - ${px}px) 100%, 0 100%, 0 ${px}px)`;

// Reusable "engraved label": JetBrains Mono, uppercase, wide tracking.
export const labelSx = {
  fontFamily: fontMono,
  fontSize: "0.625rem",
  fontWeight: 500,
  letterSpacing: "0.14em",
  textTransform: "uppercase",
  color: palette.steel,
} as const;

export const easeOutQuart = "cubic-bezier(0.25, 1, 0.5, 1)";
export const transition = (props: string[] = ["background-color", "border-color", "color"]) =>
  props.map((p) => `${p} 160ms ${easeOutQuart}`).join(", ");
