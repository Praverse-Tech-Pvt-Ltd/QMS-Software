import axios from "axios";

/** Best-effort human message from a Django REST error response. */
export function apiErrorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  if (!axios.isAxiosError(err)) return err instanceof Error ? err.message : fallback;
  const data = err.response?.data as unknown;
  if (typeof data === "string" && data.length < 300) return data;
  if (data && typeof data === "object") {
    const d = data as Record<string, unknown>;
    if (typeof d.error === "string") return d.error;
    if (typeof d.detail === "string") return d.detail;
    const first = Object.entries(d)[0];
    if (first) {
      const [k, v] = first;
      return `${k}: ${Array.isArray(v) ? v.join(" ") : String(v)}`;
    }
  }
  if (!err.response) return "Cannot reach the server. Check that the backend is running.";
  return fallback;
}
