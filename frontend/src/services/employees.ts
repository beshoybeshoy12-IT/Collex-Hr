/**
 * Employee API service.
 */

import apiClient from "./api-client";
import type { Employee, Department, Designation, PaginatedResponse, JobGrade } from "@/types";

export interface EmployeeFilters {
  page?: number;
  page_size?: number;
  department?: string;
  designation?: string;
  employment_status?: string;
  employment_type?: string;
  ordering?: string;
  search?: string;
  /** soft-deleted employees (HR) */
  archived?: boolean;
  /** employees whose job was deleted, waiting for a new one */
  no_job?: boolean;
}

export type UniqueField = "email" | "phone" | "national_id" | "biometric_id";
export type UniqueHolder = { taken: true; employee: string | null; name: string; code: string | null; archived: boolean };
export type UniqueResult = Partial<Record<UniqueField, UniqueHolder | null>>;

export const employeeService = {
  getEmployees: async (filters: EmployeeFilters = {}): Promise<PaginatedResponse<Employee>> => {
    const { data } = await apiClient.get("/employees/", { params: filters });
    return data;
  },

  getEmployee: async (id: string): Promise<Employee> => {
    const { data } = await apiClient.get(`/employees/${id}/`);
    return data;
  },

  /** Creates the login account and the employee profile in one call. */
  createEmployee: async (payload: Record<string, unknown>): Promise<Employee> => {
    const { data } = await apiClient.post("/employees/", payload);
    return data;
  },

  /** Archive: hidden from the lists, login disabled (restore brings it back). */
  deleteEmployee: async (id: string) => apiClient.delete(`/employees/${id}/`),
  restoreEmployee: async (id: string) => (await apiClient.post(`/employees/${id}/restore/`)).data,

  /** Who already uses each value (archived employees included); null = free. */
  /** the number the next new employee gets (shown in the form; given for real on save) */
  nextNumber: async (): Promise<string> => (await apiClient.get("/employees/next-number/")).data.data.number,
  checkUnique: async (values: Partial<Record<UniqueField, string>>, exclude?: string): Promise<UniqueResult> =>
    (await apiClient.get("/employees/check-unique/", { params: { ...values, exclude } })).data.data,

  updateEmployee: async (id: string, payload: Partial<Employee>): Promise<Employee> => {
    const { data } = await apiClient.patch(`/employees/${id}/`, payload);
    return data;
  },

  getDepartments: async (): Promise<PaginatedResponse<Department>> => {
    const { data } = await apiClient.get("/employees/departments/", { params: { page_size: 100 } });
    return data;
  },

  // Job levels (named and ordered by HR)
  getGrades: async (): Promise<JobGrade[]> => (await apiClient.get("/employees/grades/")).data,
  saveGrade: async ({ id, ...body }: Partial<JobGrade>): Promise<JobGrade> =>
    id ? (await apiClient.patch(`/employees/grades/${id}/`, body)).data : (await apiClient.post("/employees/grades/", body)).data,
  moveGrade: async (id: string, direction: "up" | "down"): Promise<JobGrade[]> =>
    (await apiClient.post(`/employees/grades/${id}/move/`, { direction })).data,

  getDesignations: async (): Promise<PaginatedResponse<Designation>> => {
    const { data } = await apiClient.get("/employees/designations/", { params: { page_size: 100 } });
    return data;
  },
};
