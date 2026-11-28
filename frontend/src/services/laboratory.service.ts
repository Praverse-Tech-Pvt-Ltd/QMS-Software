import api from "./api";

export type SampleType = "raw_material" | "in_process" | "finished" | "stability" | "environmental";
/** Mirrors Sample.TYPES in backend/laboratory/models.py. */
export const SAMPLE_TYPE_OPTIONS: { value: SampleType; label: string }[] = [
  { value: "raw_material", label: "Raw Material" },
  { value: "in_process", label: "In-Process" },
  { value: "finished", label: "Finished Product" },
  { value: "stability", label: "Stability" },
  { value: "environmental", label: "Environmental" },
];

export type SampleStatus = "received" | "testing" | "completed" | "released" | "rejected";

/** Decimal fields are strings (DRF DecimalField) — keep them as-is to preserve precision. */
export interface TestResult {
  id: string;
  test_request: string;
  /** Name of the owning test request, supplied by the backend. */
  parameter: string;
  result_value: string;
  unit: string;
  specification_lower: string | null;
  specification_upper: string | null;
  pass_fail: "pass" | "fail";
  entered_by: number;
  entered_at: string;
}

export interface TestRequest {
  id: string;
  sample: string;
  test_name: string;
  method: string;
  assigned_analyst: number | null;
  due_date: string | null;
  status: "pending" | "in_progress" | "completed";
  status_display: string;
  /** One-to-one; null until a result is entered. */
  result: TestResult | null;
}

export interface Sample {
  id: string;
  sample_number: string;
  product: string;
  batch_lot: string;
  sample_type: SampleType;
  sample_type_display: string;
  received_date: string;
  received_by: number;
  status: SampleStatus;
  status_display: string;
  created_at: string;
  updated_at: string;
  test_requests: TestRequest[];
}

/** POST /v1/laboratory/samples/ — received_by defaults to the logged-in user. */
export interface NewSample {
  product: string;
  batch_lot: string;
  sample_type: SampleType;
  received_date: string;
}

export interface NewTestRequest {
  sample: string;
  test_name: string;
  method?: string;
  assigned_analyst?: number | null;
  due_date?: string | null;
}

/** Enter-result payload; specification limits are optional decimal strings. */
export interface EnterResultRequest {
  test_request_id: string;
  result_value: string;
  unit: string;
  specification_lower?: string;
  specification_upper?: string;
}

/** `oos_triggered` / `oos_id` live on this response only, not on TestResult. */
export interface EnterResultResponse {
  result: TestResult;
  pass_fail: "pass" | "fail";
  oos_triggered: boolean;
  oos_id: string | null;
}

/** "95.0000 – 105.0000 %", "≥ 95.0000 %", "≤ 105.0000 %", or null when no limits. */
export function formatSpecification(r: Pick<TestResult, "specification_lower" | "specification_upper" | "unit">): string | null {
  const { specification_lower: lo, specification_upper: hi, unit } = r;
  const u = unit ? ` ${unit}` : "";
  if (lo != null && hi != null) return `${lo} – ${hi}${u}`;
  if (lo != null) return `≥ ${lo}${u}`;
  if (hi != null) return `≤ ${hi}${u}`;
  return null;
}

export interface Instrument {
  id: string;
  instrument_id: string;
  name: string;
  model: string;
  manufacturer: string;
  location: string;
  department: string;
  calibration_frequency_days: number;
  last_calibration_date: string | null;
  next_calibration_date: string | null;
  status: "active" | "due" | "overdue" | "out_of_service";
  status_display: string;
  calibration_records?: CalibrationRecord[];
  created_at: string;
  updated_at: string;
}

export interface CalibrationRecord {
  id: string;
  instrument: string;
  calibration_date: string;
  performed_by: string;
  performed_by_name: string;
  calibration_type: "internal" | "external";
  calibration_type_display: string;
  result: "pass" | "fail" | "adjusted";
  result_display: string;
  certificate_number: string;
  next_due_date: string;
  created_at: string;
}

export interface NewCalibrationRecord {
  calibration_date: string;
  calibration_type: "internal" | "external";
  result: "pass" | "fail" | "adjusted";
  certificate_number?: string;
  next_due_date: string;
  esig_password: string;
}

export const instrumentsService = {
  async list(): Promise<Instrument[]> {
    const response = await api.get<Instrument[]>("/v1/laboratory/instruments/");
    return response.data;
  },

  async getById(id: string): Promise<Instrument> {
    const response = await api.get<Instrument>(`/v1/laboratory/instruments/${id}/`);
    return response.data;
  },

  async create(data: Partial<Instrument>): Promise<Instrument> {
    const response = await api.post<Instrument>("/v1/laboratory/instruments/", data);
    return response.data;
  },

  async overdue(): Promise<Instrument[]> {
    const response = await api.get<Instrument[]>("/v1/laboratory/instruments/overdue/");
    return response.data;
  },

  async listCalibrations(instrumentId: string): Promise<CalibrationRecord[]> {
    const response = await api.get<CalibrationRecord[]>(`/v1/laboratory/instruments/${instrumentId}/calibrations/`);
    return response.data;
  },

  async recordCalibration(instrumentId: string, data: NewCalibrationRecord): Promise<CalibrationRecord> {
    const response = await api.post<CalibrationRecord>(
      `/v1/laboratory/instruments/${instrumentId}/calibrations/`,
      data
    );
    return response.data;
  },
};

export const laboratoryService = {
  // Mounted at api/v1/laboratory/ (config/urls.py). Lists are plain arrays (no pagination).
  async listSamples(params?: Record<string, string>): Promise<Sample[]> {
    const response = await api.get<Sample[]>("/v1/laboratory/samples/", { params });
    return response.data;
  },

  async getSample(id: string): Promise<Sample> {
    const response = await api.get<Sample>(`/v1/laboratory/samples/${id}/`);
    return response.data;
  },

  async createSample(data: NewSample): Promise<Sample> {
    const response = await api.post<Sample>("/v1/laboratory/samples/", data);
    return response.data;
  },

  async listTestRequests(params?: Record<string, string>): Promise<TestRequest[]> {
    const response = await api.get<TestRequest[]>("/v1/laboratory/test-requests/", { params });
    return response.data;
  },

  async getTestRequest(id: string): Promise<TestRequest> {
    const response = await api.get<TestRequest>(`/v1/laboratory/test-requests/${id}/`);
    return response.data;
  },

  async createTestRequest(data: NewTestRequest): Promise<TestRequest> {
    const response = await api.post<TestRequest>("/v1/laboratory/test-requests/", data);
    return response.data;
  },

  /**
   * Enter a result for a pending test request (Phase 6 Block 12).
   * Real backend contract: POST /v1/laboratory/samples/:sampleId/results/
   * via SampleViewSet.add_result — there is no standalone /laboratory/results/ endpoint.
   */
  async enterResult(
    sampleId: string,
    data: EnterResultRequest
  ): Promise<EnterResultResponse> {
    const response = await api.post<EnterResultResponse>(
      `/v1/laboratory/samples/${sampleId}/results/`,
      data
    );
    return response.data;
  },

  async generateCOA(sampleId: string): Promise<Blob> {
    const response = await api.post(`/v1/laboratory/samples/${sampleId}/coa/`, {}, { responseType: "blob" });
    return response.data;
  },

  async transition(sampleId: string, action: string, reason?: string, esigPassword?: string): Promise<Sample> {
    const response = await api.post<Sample>(`/v1/laboratory/samples/${sampleId}/transition/`, {
      action,
      reason,
      esig_password: esigPassword,
    });
    return response.data;
  },
};
