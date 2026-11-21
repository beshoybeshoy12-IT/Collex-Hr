import apiClient from "./api-client";
import { downloadFile, type ExportOutput } from "./files";
import type {
  Loan,
  PaginatedResponse,
  PayrollPolicy,
  PayrollRun,
  PayrollStatutory,
  Payslip,
  PolicyMember,
  SalaryComponent,
  SalaryStructure,
} from "@/types";
import { saveBlob } from "@/lib/utils";

export interface PayslipFilters {
  page?: number;
  page_size?: number;
  employee?: string;
  payroll_run?: string;
}

/** Employees and/or whole departments to apply something to. */
export interface Targets {
  employees: string[];
  departments: string[];
}

const list = async <T>(url: string, params: Record<string, unknown> = {}): Promise<PaginatedResponse<T>> =>
  (await apiClient.get(url, { params: { page_size: 100, ...params } })).data;

const save = async <T extends { id?: string }>(url: string, body: Partial<T>) =>
  body.id ? (await apiClient.patch(`${url}${body.id}/`, body)).data : (await apiClient.post(url, body)).data;

export const payrollService = {
  /** HR: every payslip. Others: only their own approved payslips. */
  getPayslips: async (filters: PayslipFilters = {}): Promise<PaginatedResponse<Payslip>> => {
    const { data } = await apiClient.get("/payroll/payslips/", { params: filters });
    return data;
  },

  getMyPayslips: async (): Promise<PaginatedResponse<Payslip>> => {
    const { data } = await apiClient.get("/me/payslips/");
    return data;
  },

  downloadPayslip: async (id: string, filename: string) => {
    const response = await apiClient.get(`/payroll/payslips/${id}/download/`, { responseType: "blob" });
    saveBlob(response.data, filename, "application/pdf");
  },

  // Runs
  getRuns: () => list<PayrollRun>("/payroll/runs/"),
  generate: async (year: number, month: number, regenerate = false) =>
    (await apiClient.post("/payroll/runs/generate/", { year, month, regenerate })).data,
  approve: async (id: string) => (await apiClient.post(`/payroll/runs/${id}/approve/`)).data,
  markPaid: async (id: string) => (await apiClient.post(`/payroll/runs/${id}/mark-paid/`)).data,
  cancel: async (id: string) => (await apiClient.post(`/payroll/runs/${id}/cancel/`)).data,
  /** Payroll totals over a range of months (YYYY-MM). */
  periodReport: (from: string, to: string, output: ExportOutput, lang: string) =>
    downloadFile("/reports/payroll/", { from_month: from, to_month: to, output, lang }, `payroll_${from}_${to}.${output}`),
  /** Full payroll report of a run (Excel adds a bank sheet). */
  exportRunReport: (run: PayrollRun, output: ExportOutput, lang: string) =>
    downloadFile(`/payroll/runs/${run.id}/export/`, { output, lang }, `payroll_${run.year}_${String(run.month).padStart(2, "0")}.${output}`),
  exportRun: async (run: PayrollRun) => {
    const response = await apiClient.get(`/payroll/runs/${run.id}/export/`, { responseType: "blob" });
    saveBlob(response.data, `payroll_${run.year}_${String(run.month).padStart(2, "0")}.csv`, "text/csv");
  },

  // Policies (company rules per employee group)
  policies: () => list<PayrollPolicy>("/payroll/policies/"),
  savePolicy: (p: Partial<PayrollPolicy>) => save<PayrollPolicy>("/payroll/policies/", p),
  deletePolicy: async (id: string) => apiClient.delete(`/payroll/policies/${id}/`),
  policyMembers: async (id: string): Promise<PolicyMember[]> =>
    (await apiClient.get(`/payroll/policies/${id}/members/`)).data.data,
  assignPolicy: async (id: string, targets: Targets) =>
    (await apiClient.post(`/payroll/policies/${id}/assign/`, targets)).data,

  // Salary elements: allowances / deductions and grade structures
  components: () => list<SalaryComponent>("/payroll/components/"),
  saveComponent: (c: Partial<SalaryComponent>) => save<SalaryComponent>("/payroll/components/", c),
  deleteComponent: async (id: string) => apiClient.delete(`/payroll/components/${id}/`),
  structures: () => list<SalaryStructure>("/payroll/structures/"),
  saveStructure: (s: Partial<SalaryStructure>) => save<SalaryStructure>("/payroll/structures/", s),
  deleteStructure: async (id: string) => apiClient.delete(`/payroll/structures/${id}/`),
  assignStructure: async (id: string, targets: Targets & { effective_from: string }) =>
    (await apiClient.post(`/payroll/structures/${id}/assign/`, targets)).data,

  // Loans / salary advances
  loans: (params: Record<string, unknown> = {}) => list<Loan>("/payroll/loans/", params),
  createLoan: async (body: { employee: string; amount: string; installments_count: number; start_year: number; start_month: number; notes: string }) =>
    (await apiClient.post("/payroll/loans/", body)).data,
  cancelLoan: async (id: string) => (await apiClient.post(`/payroll/loans/${id}/cancel/`)).data,

  // Statutory figures (insurance & income tax)
  getStatutory: async (): Promise<PayrollStatutory> => (await apiClient.get("/payroll/settings/")).data,
  saveStatutory: async (payload: Partial<PayrollStatutory>): Promise<PayrollStatutory> =>
    (await apiClient.patch("/payroll/settings/", payload)).data,
};
