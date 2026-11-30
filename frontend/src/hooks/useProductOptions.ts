import { useEffect, useState } from "react";
import { laboratoryService } from "../services/laboratory.service";

/**
 * The backend has no product master/endpoint. Suggestions are the distinct product
 * names already present on laboratory samples; callers must still allow free text.
 */
export function useProductOptions() {
  const [options, setOptions] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    laboratoryService.listSamples()
      .then((samples) => {
        if (!cancelled) setOptions([...new Set(samples.map((s) => s.product))].sort((a, b) => a.localeCompare(b)));
      })
      .catch(() => { if (!cancelled) setOptions([]); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  return { options, loading };
}
