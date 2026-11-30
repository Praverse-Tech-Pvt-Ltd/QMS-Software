/**
 * Translucent version of a colour. Unlike MUI's `alpha()`, this accepts CSS variables
 * (`var(--q-em)`) as well as hex/rgb values, which is what the mode-aware tokens produce.
 */
export function alpha(colour: string, opacity: number): string {
  const pct = Math.round(Math.min(1, Math.max(0, opacity)) * 1000) / 10;
  return `color-mix(in srgb, ${colour} ${pct}%, transparent)`;
}
