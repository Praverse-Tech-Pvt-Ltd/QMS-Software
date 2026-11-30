/**
 * String-based decimal helpers. Pharmaceutical values are kept as strings end to end;
 * these helpers never convert to floating point. Limits match the backend
 * DecimalField(max_digits=12, decimal_places=4).
 */

const DECIMAL_RE = /^-?\d{1,8}(\.\d{1,4})?$/;
const SCALE = 4;

export function isValidDecimal(value: string): boolean {
  return DECIMAL_RE.test(value.trim());
}

/** Scaled integer (value × 10^4) for exact comparison. Caller must validate first. */
function toScaled(value: string): bigint {
  const v = value.trim();
  const negative = v.startsWith("-");
  const [whole, frac = ""] = (negative ? v.slice(1) : v).split(".");
  const scaled = BigInt(whole + frac.padEnd(SCALE, "0"));
  return negative ? -scaled : scaled;
}

/** True when a > b, compared exactly. Both inputs must pass isValidDecimal. */
export function decimalGreaterThan(a: string, b: string): boolean {
  return toScaled(a) > toScaled(b);
}

export const DECIMAL_HELP = "Up to 8 digits before and 4 after the decimal point";
