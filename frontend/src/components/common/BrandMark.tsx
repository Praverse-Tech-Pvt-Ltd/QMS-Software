import { Box } from "@mui/material";

// Obsidian monolith: two ivory slabs joined by a diagonal beam of emerald light
// (the "verified" signal). Solid and symmetric, so it also engraves cleanly.
export default function BrandMark({ size = 28 }: { size?: number }) {
  return (
    <Box component="svg" aria-hidden viewBox="0 0 100 110" sx={{ width: size * 0.93, height: size, flexShrink: 0 }}>
      <polygon points="10,22 34,14 34,96 10,96" fill="var(--q-ink)" />
      <polygon points="66,22 90,14 90,96 66,96" fill="var(--q-ink)" />
      <polygon points="34,14 66,74 66,96 34,36" fill="var(--q-em)" />
    </Box>
  );
}
