import apiClient from "./api-client";
import type { Payslip, PaginatedResponse } from "@/types";

export interface PayslipFilters {
  page?: number;
  page_size?: number;
  employee?: string;
  payroll_run?: string;
}

export const payrollService = {
  getPayslips: async (filters: PayslipFilters = {}): Promise<PaginatedResponse<Payslip>> => {
    const { data } = await apiClient.get("/payroll/payslips/", { params: filters });
    return data;
  },

  getPayslip: async (id: string): Promise<Payslip> => {
    const { data } = await apiClient.get(`/payroll/payslips/${id}/`);
    return data;
  },

  downloadPayslip: async (id: string, filename: string) => {
    const response = await apiClient.get(`/payroll/payslips/${id}/download/`, {
      responseType: 'blob',
    });
    
    // Create blob link to download
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', filename);
    document.body.appendChild(link);
    link.click();
    
    // Cleanup
    link.parentNode?.removeChild(link);
    window.URL.revokeObjectURL(url);
  },
};
