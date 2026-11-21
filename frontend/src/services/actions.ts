/** Administrative actions on employees: investigation, suspension, penalties, rewards, end of service. */

import apiClient from "./api-client";
import { cleanParams, downloadFile, type ExportOutput } from "./files";
import type { ActionType, EmployeeAction, PaginatedResponse } from "@/types";

export interface ActionFilters {
  page?: number;
  page_size?: number;
  employee?: string;
  action_type?: ActionType | "";
  status?: string;
  department?: string;
  search?: string;
  from_date?: string;
  to_date?: string;
}

export type ActionPayload = Partial<{
  employee: string;
  action_type: ActionType;
  action_date: string;
  subject: string;
  details: string;
  start_date: string | null;
  end_date: string | null;
  pay_percent: number;
  days: string | null;
  amount: string | null;
  payroll_month: string | null;
  investigation_at: string | null;
  investigator: string;
  termination_reason: string;
  disable_login: boolean;
  new_designation: string | null;
  new_department: string | null;
  new_salary: string | null;
  visible_to_employee: boolean;
  /** investigation + precautionary suspension in one go */
  suspend: { start_date: string; end_date: string } | null;
}>;

const BASE = "/employees/actions/";

export const actionService = {
  list: async (filters: ActionFilters = {}): Promise<PaginatedResponse<EmployeeAction>> =>
    (await apiClient.get(BASE, { params: cleanParams({ ...filters }) })).data,
  create: async (payload: ActionPayload): Promise<EmployeeAction> => (await apiClient.post(BASE, payload)).data,
  update: async (id: string, payload: ActionPayload): Promise<EmployeeAction> =>
    (await apiClient.patch(`${BASE}${id}/`, payload)).data,
  /** Close an investigation: cleared, or penalized with the penalty to record. */
  close: async (id: string, outcome: "CLEARED" | "PENALIZED", outcome_notes: string, penalty?: ActionPayload) =>
    (await apiClient.post(`${BASE}${id}/close/`, { outcome, outcome_notes, penalty: penalty ?? null })).data,
  /** End a running suspension; the employee is back on `return_date`. */
  lift: async (id: string, return_date: string) => (await apiClient.post(`${BASE}${id}/lift/`, { return_date })).data,
  cancel: async (id: string, reason: string) => (await apiClient.post(`${BASE}${id}/cancel/`, { reason })).data,

  letter: (a: EmployeeAction, lang: string) =>
    downloadFile(`${BASE}${a.id}/pdf/`, { lang }, `${a.reference}_${a.employee_code}.pdf`),
  minutes: (a: EmployeeAction, lang: string) =>
    downloadFile(`${BASE}${a.id}/minutes/`, { lang }, `${a.reference}_minutes.pdf`),
  exportReport: (filters: ActionFilters, output: ExportOutput, lang: string) =>
    downloadFile(`${BASE}export/`, cleanParams({ ...filters, page: undefined, page_size: undefined, output, lang }),
      `actions.${output}`),
};
