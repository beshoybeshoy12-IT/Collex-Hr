import apiClient from "./api-client";
import { cleanParams, downloadFile, type ExportOutput } from "./files";
import type { EmployeeRequest, PaginatedResponse, RequestType } from "@/types";

export interface RequestFilters {
  page?: number;
  page_size?: number;
  status?: string;
  request_type?: RequestType | "";
  awaiting_my_approval?: boolean;
  search?: string;
  department?: string;
  from_date?: string;
  to_date?: string;
}

export type RequestPayload = Partial<{
  request_type: RequestType;
  start_date: string;
  end_date: string;
  from_time: string;
  to_time: string;
  permission_kind: string;
  corrected_check_in: string;
  corrected_check_out: string;
  destination: string;
  amount: string;
  installments: number;
  addressed_to: string;
  reason: string;
  /** HR filing for an employee */
  employee: string;
  approve_now: boolean;
}>;

export const requestService = {
  list: async (filters: RequestFilters = {}): Promise<PaginatedResponse<EmployeeRequest>> => {
    const { data } = await apiClient.get("/requests/", { params: filters });
    return data;
  },

  mine: async (filters: RequestFilters = {}): Promise<PaginatedResponse<EmployeeRequest>> => {
    const { data } = await apiClient.get("/me/requests/", { params: filters });
    return data;
  },

  create: async (payload: RequestPayload): Promise<EmployeeRequest> => {
    const { data } = await apiClient.post("/requests/", payload);
    return data;
  },

  /** HR edit (requests.approve), until final approval. */
  update: async (id: string, payload: RequestPayload): Promise<EmployeeRequest> =>
    (await apiClient.patch(`/requests/${id}/`, payload)).data,

  approve: async (id: string, remarks?: string) => (await apiClient.post(`/requests/${id}/approve/`, { remarks })).data,
  reject: async (id: string, remarks?: string) => (await apiClient.post(`/requests/${id}/reject/`, { remarks })).data,
  cancel: async (id: string) => (await apiClient.post(`/requests/${id}/cancel/`)).data,

  /** Filled, signable form of a request. */
  downloadForm: (r: EmployeeRequest, lang: string) =>
    downloadFile(`/requests/${r.id}/pdf/`, { lang }, `request_${r.request_type.toLowerCase()}_${r.employee_code}.pdf`),
  blankForm: (type: RequestType, lang: string) =>
    downloadFile("/requests/blank-form/", { request_type: type, lang }, `form_${type.toLowerCase()}.pdf`),
  /** Requests report with the same filters as the list. */
  exportReport: (filters: RequestFilters, output: ExportOutput, lang: string) =>
    downloadFile("/requests/export/", cleanParams({ ...filters, output, lang }), `requests.${output}`),
};
