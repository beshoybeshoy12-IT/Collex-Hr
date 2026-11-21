import apiClient from "./api-client";
import { cleanParams, downloadFile, type ExportOutput } from "./files";
import type { ApiEnvelope, LeaveBalance, LeaveRequest, LeaveType, PaginatedResponse, SubstituteCandidate } from "@/types";

export interface LeaveFilters {
  page?: number;
  page_size?: number;
  status?: string;
  employee?: string;
  leave_type?: string;
  awaiting_my_approval?: boolean;
  search?: string;
  from_date?: string;
  to_date?: string;
}

export interface LeaveReportFilters {
  status?: string;
  search?: string;
  leave_type?: string;
  department?: string;
  from_date?: string;
  to_date?: string;
}

export interface LeavePayload {
  leave_type: string;
  start_date: string;
  end_date: string;
  reason: string;
  is_half_day?: boolean;
  /** HR filing for an employee */
  employee?: string;
  approve_now?: boolean;
  /** the acting employee; null / "" = none */
  substitute?: string | null;
}

function body(payload: Partial<LeavePayload>, attachment?: File | null) {
  if (!attachment) return { data: payload, config: undefined };
  const form = new FormData();
  Object.entries(payload).forEach(([k, v]) => v !== undefined && form.append(k, v === null ? "" : String(v)));
  form.append("attachment", attachment);
  return { data: form, config: { headers: { "Content-Type": "multipart/form-data" } } };
}

export const leaveService = {
  /** All requests visible to the caller (own, team or company). */
  getRequests: async (filters: LeaveFilters = {}): Promise<PaginatedResponse<LeaveRequest>> => {
    const { data } = await apiClient.get("/leaves/requests/", { params: filters });
    return data;
  },

  /** Only the caller's own requests. */
  getMyRequests: async (filters: LeaveFilters = {}): Promise<PaginatedResponse<LeaveRequest>> => {
    const { data } = await apiClient.get("/me/leaves/", { params: filters });
    return data;
  },

  /** Sends multipart when an attachment (e.g. medical report) is included. */
  createRequest: async (payload: LeavePayload, attachment?: File | null): Promise<LeaveRequest> => {
    const { data, config } = body(payload, attachment);
    return (await apiClient.post("/leaves/requests/", data, config)).data;
  },

  /** HR edit (leaves.manage). */
  updateRequest: async (id: string, payload: Partial<LeavePayload>, attachment?: File | null): Promise<LeaveRequest> => {
    const { data, config } = body(payload, attachment);
    return (await apiClient.patch(`/leaves/requests/${id}/`, data, config)).data;
  },

  approveRequest: async (id: string, remarks?: string) => {
    const { data } = await apiClient.post(`/leaves/requests/${id}/approve/`, { remarks });
    return data;
  },

  rejectRequest: async (id: string, remarks?: string) => {
    const { data } = await apiClient.post(`/leaves/requests/${id}/reject/`, { remarks });
    return data;
  },

  /** Filled, signable leave form. */
  downloadForm: (r: LeaveRequest, lang: string) =>
    downloadFile(`/leaves/requests/${r.id}/pdf/`, { lang }, `leave_${r.employee_code ?? ""}_${r.start_date}.pdf`),
  blankForm: (lang: string) => downloadFile("/leaves/requests/blank-form/", { lang }, "leave_form.pdf"),
  /** Leave report with the same filters as the list. */
  exportReport: (filters: LeaveReportFilters, output: ExportOutput, lang: string) =>
    downloadFile("/leaves/requests/export/", cleanParams({ ...filters, output, lang }), `leaves.${output}`),

  cancelRequest: async (id: string) => {
    const { data } = await apiClient.post(`/leaves/requests/${id}/cancel/`);
    return data;
  },

  /** who may act for the employee (default: me) in these dates */
  substitutes: async (params: { employee?: string; start_date: string; end_date: string }): Promise<SubstituteCandidate[]> =>
    (await apiClient.get("/leaves/requests/substitutes/", { params: cleanParams(params) })).data.data,
  /** requests in which I am (asked to be) the acting employee */
  covering: async (): Promise<LeaveRequest[]> => (await apiClient.get("/leaves/requests/covering/")).data.data,
  answerSubstitute: async (id: string, accept: boolean, note?: string) =>
    (await apiClient.post(`/leaves/requests/${id}/substitute-answer/`, { accept, note: note ?? "" })).data,
  setSubstitute: async (id: string, substitute: string | null) =>
    (await apiClient.post(`/leaves/requests/${id}/substitute/`, { substitute })).data,
  updateType: async (id: string, patch: Partial<LeaveType>): Promise<LeaveType> =>
    (await apiClient.patch(`/leaves/types/${id}/`, patch)).data,

  getTypes: async (): Promise<PaginatedResponse<LeaveType>> => {
    const { data } = await apiClient.get("/leaves/types/", { params: { page_size: 100 } });
    return data;
  },

  getMyBalances: async (year?: number): Promise<LeaveBalance[]> => {
    const { data } = await apiClient.get<ApiEnvelope<LeaveBalance[]>>("/me/leave-balances/", {
      params: year ? { year } : {},
    });
    return data.data;
  },
};
