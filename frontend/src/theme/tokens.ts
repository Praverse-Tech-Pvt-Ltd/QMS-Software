// Design tokens: "Obsidian Technology" (Design 3 from the NexGen design review),
// with a warm cream light mode.
//
// Every colour the UI uses is a CSS variable (`var(--q-...)`), defined per mode in
// `modes` below and injected by ThemeModeProvider. Components therefore never need
// to know which mode is active: `color.ink` is ivory on the dark graphite slabs and
// graphite on the cream paper.
//
// Property names are kept from the earlier light theme so every file that does
// `import { color as T }` keeps working.

export type Mode = "dark" | "light";

type ModeValues = {
  void: string; // page background
  sidebar: string; // nav rail
  surface: string; // cards / slabs
  slab: string; // inputs, table heads, raised wells
  slab2: string; // chips, pressed states
  edge: string; // hairlines
  edgeSoft: string; // row dividers
  borderStrong: string;
  ink: string; // primary text
  mute: string; // secondary text
  steel: string; // muted text / engraved labels
  em: string; // accent (verified / active)
  emL: string; // accent used as text on the surface (readable in both modes)
  emD: string; // deep accent (gradient foot, pressed)
  amber: string;
  red: string;
  info: string;
  onAccent: string; // text on a solid accent button
  emSoft: string;
  amberSoft: string;
  redSoft: string;
  infoSoft: string;
  wash: string; // hover wash
  lit: string; // 1px lit top edge on slabs
  hdrFrom: string; // header bar gradient
  hdrTo: string;
  glow1: string; // overhead light, top right
  glow2: string; // secondary light, bottom left (light mode only)
  scrim: string;
  disabled: string;
  shadowFloat: string;
};

export const modes: Record<Mode, ModeValues> = {
  // Dark-first: graphite slabs, ivory text, one emerald light.
  dark: {
    void: "#0B0C0D",
    sidebar: "#101213",
    surface: "#141617",
    slab: "#1C1F21",
    slab2: "#24282A",
    edge: "#33383B",
    edgeSoft: "#26292B",
    borderStrong: "#454B4F",
    ink: "#ECE9E1",
    mute: "#9EA5A9",
    steel: "#8C9398",
    em: "#12B886",
    emL: "#7FF0C8",
    emD: "#0B7A59",
    amber: "#E0A93B",
    red: "#F0614F",
    info: "#7FB5D6",
    onAccent: "#06261C",
    emSoft: "rgba(18, 184, 134, 0.16)",
    amberSoft: "rgba(224, 169, 59, 0.16)",
    redSoft: "rgba(240, 97, 79, 0.16)",
    infoSoft: "rgba(127, 181, 214, 0.16)",
    wash: "rgba(236, 233, 225, 0.05)",
    lit: "rgba(236, 233, 225, 0.04)",
    hdrFrom: "#1E2123",
    hdrTo: "#16181A",
    glow1: "rgba(18, 184, 134, 0.10)",
    glow2: "rgba(18, 184, 134, 0)",
    scrim: "rgba(5, 6, 6, 0.72)",
    disabled: "#5E6569",
    shadowFloat: "0 12px 32px -8px rgba(0, 0, 0, 0.7), 0 0 0 1px rgba(236, 233, 225, 0.06)",
  },
  // Cream light: warm paper, graphite ink, the same emerald (a shade deeper for contrast),
  // with a faint emerald light top-right and a warm amber light bottom-left so the page
  // does not read as flat white.
  light: {
    void: "#F3EDDF",
    sidebar: "#ECE4D1",
    surface: "#FCF9F1",
    slab: "#F5EFE0",
    slab2: "#EAE1CB",
    edge: "#DDD2B8",
    edgeSoft: "#E8DFC9",
    borderStrong: "#C4B896",
    ink: "#1E2124",
    mute: "#575C60",
    steel: "#7C7F7C",
    em: "#0E9B72",
    emL: "#0A6B4D",
    emD: "#0B7A59",
    amber: "#9A6208",
    red: "#B8372A",
    info: "#2F6E93",
    onAccent: "#FFFFFF",
    emSoft: "rgba(14, 155, 114, 0.12)",
    amberSoft: "rgba(184, 121, 31, 0.14)",
    redSoft: "rgba(184, 55, 42, 0.11)",
    infoSoft: "rgba(47, 110, 147, 0.11)",
    wash: "rgba(30, 33, 36, 0.05)",
    lit: "rgba(255, 255, 255, 0.85)",
    hdrFrom: "#FFFCF4",
    hdrTo: "#F4EDDA",
    glow1: "rgba(14, 155, 114, 0.11)",
    glow2: "rgba(214, 168, 74, 0.16)",
    scrim: "rgba(40, 34, 20, 0.45)",
    disabled: "#A9A38F",
    shadowFloat: "0 14px 34px -10px rgba(74, 58, 20, 0.28), 0 0 0 1px rgba(74, 58, 20, 0.08)",
  },
};

// Variable names, one per ModeValues key.
const VAR: Record<keyof ModeValues, string> = {
  void: "--q-void",
  sidebar: "--q-sidebar",
  surface: "--q-surface",
  slab: "--q-slab",
  slab2: "--q-slab2",
  edge: "--q-edge",
  edgeSoft: "--q-edge-soft",
  borderStrong: "--q-border-strong",
  ink: "--q-ink",
  mute: "--q-mute",
  steel: "--q-steel",
  em: "--q-em",
  emL: "--q-em-l",
  emD: "--q-em-d",
  amber: "--q-amber",
  red: "--q-red",
  info: "--q-info",
  onAccent: "--q-on-accent",
  emSoft: "--q-em-soft",
  amberSoft: "--q-amber-soft",
  redSoft: "--q-red-soft",
  infoSoft: "--q-info-soft",
  wash: "--q-wash",
  lit: "--q-lit",
  hdrFrom: "--q-hdr-from",
  hdrTo: "--q-hdr-to",
  glow1: "--q-glow-1",
  glow2: "--q-glow-2",
  scrim: "--q-scrim",
  disabled: "--q-disabled",
  shadowFloat: "--q-shadow-float",
};

const ref = (k: keyof ModeValues) => `var(${VAR[k]})`;

/** CSS text declaring every variable for one mode. */
export const cssVariables = (mode: Mode) =>
  (Object.keys(VAR) as (keyof ModeValues)[]).map((k) => `${VAR[k]}: ${modes[mode][k]};`).join(" ");

/** Variable references, for use in `sx`, inline styles and theme overrides. */
export const v = Object.fromEntries((Object.keys(VAR) as (keyof ModeValues)[]).map((k) => [k, ref(k)])) as Record<
  keyof ModeValues,
  string
>;

export const color = {
  canvas: v.void, // page background
  surface: v.surface, // slabs / cards
  sidebar: v.sidebar, // nav rail
  border: v.edge,
  borderStrong: v.borderStrong,

  ink: v.ink, // primary text
  textSecondary: v.mute,
  textMuted: v.steel,

  accent: v.em,
  accentHover: v.emL,
  accentSoft: v.emSoft,

  success: v.emL,
  successSoft: v.emSoft,
  warning: v.amber,
  warningSoft: v.amberSoft,
  error: v.red,
  errorSoft: v.redSoft,
  info: v.info,
  infoSoft: v.infoSoft,

  onAccent: v.onAccent, // text on a solid accent button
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
  color: v.steel,
} as const;

export const easeOutQuart = "cubic-bezier(0.25, 1, 0.5, 1)";
export const transition = (props: string[] = ["background-color", "border-color", "color"]) =>
  props.map((p) => `${p} 160ms ${easeOutQuart}`).join(", ");
