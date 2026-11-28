import api from "./api";

/** Legacy flat current-state counts (the backend PDF reads these). */
export interface ManagementReviewLegacyKPIs {
  open_capas: number;
  overdue_complaints: number;
  open_oos: number;
  open_findings: number;
  expiring_suppliers: number;
  open_ncs: number;
}

/**
 * GET /v1/reports/management-review/. `total` counts records in the period;
 * open/overdue/critical/high/expiring_soon are snapshots as of today.
 * `null` means "not computable" (never 0) — render it as "—".
 */
export interface ManagementReviewKPIs {
  kpis: ManagementReviewLegacyKPIs;
  period_start: string;
  period_end: string;
  deviations: { total: number; open: number; overdue: number | null };
  capas: { total: number; open: number; overdue: number };
  audits: { total: number; open_findings: number; critical_findings: number };
  complaints: { total: number; critical: number; overdue: number };
  risks: { total: number; critical: number; high: number };
  training: { total_assignments: number; overdue: number; compliance_rate: number | null };
  suppliers: { total: number; expiring_soon: number };
}

/** Shape written by APQRGenerateView; keys are not guaranteed on older records. */
export interface APQRContent {
  product_summary?: string;
  deviations?: { total: number };
  capas?: { total: number; closed: number };
  oos?: { total: number };
  complaints?: { total: number };
  recommendations?: string[];
}

export interface APQRReport {
  id: string;
  product: string;
  period_start: string;
  period_end: string;
  status: "draft" | "under_review" | "approved";
  status_display: string;
  generated_at: string;
  approved_by: number | null;
  content: APQRContent;
}

export interface GenerateAPQRRequest {
  product: string;
  year: number;
}

export type SPCMetric = "deviation_rate" | "capa_cycle_time" | "oos_rate" | "complaint_rate";

export interface SPCData {
  values: number[];
  dates: string[];
  mean: number;
  ucl: number;
  lcl: number;
}

export const reportsService = {
  // All endpoints are mounted under api/v1/ (config/urls.py); `api` adds the /api prefix.
  async getSPC(metric: SPCMetric, months = 12, product?: string): Promise<SPCData> {
    const response = await api.get<SPCData>("/v1/reports/spc/", {
      params: { metric, months, product },
    });
    return response.data;
  },

  async getManagementReview(
    params?: { period_start?: string; period_end?: string; format?: "json" | "pdf" }
  ): Promise<ManagementReviewKPIs> {
    const response = await api.get<ManagementReviewKPIs>("/v1/reports/management-review/", {
      params,
    });
    return response.data;
  },

  async getAPQR(id: string): Promise<APQRReport> {
    const response = await api.get<APQRReport>(`/v1/reports/apqr/${id}/`);
    return response.data;
  },

  /**
   * Requires role Admin / QA Head / QA Manager (403 otherwise) and `product` + `year`
   * (400 otherwise). Errors propagate; callers surface them with apiErrorMessage().
   * NOTE: the backend has no "list APQRs" route, so there is deliberately no listAPQR.
   */
  async generateAPQR(data: GenerateAPQRRequest): Promise<APQRReport> {
    const response = await api.post<APQRReport>("/v1/reports/apqr/generate/", data);
    return response.data;
  },

  async exportAuditTrail(params: {
    module?: string;
    record_id?: string;
    date_from?: string;
    date_to?: string;
    format: "pdf" | "excel";
  }): Promise<Blob> {
    const response = await api.get("/v1/audit-trail/", {
      params,
      responseType: "blob",
    });
    return response.data;
  },

  async exportAPQR(id: string): Promise<Blob> {
    const response = await api.get(`/v1/reports/apqr/${id}/export/`, { responseType: "blob" });
    return response.data;
  },

  async exportManagementReview(period?: string): Promise<Blob> {
    const response = await api.get("/v1/reports/management-review/", {
      params: { format: "pdf", ...(period ? { period } : {}) },
      responseType: "blob",
    });
    return response.data;
  },
};
