/**
 * Employee API service.
 */

import apiClient from "./api-client";
import type { Employee, Department, Designation, PaginatedResponse } from "@/types";

export interface EmployeeFilters {
  page?: number;
  page_size?: number;
  department?: string;
  designation?: string;
  employment_status?: string;
  employment_type?: string;
  ordering?: string;
  search?: string;
}

export const employeeService = {
  getEmployees: async (filters: EmployeeFilters = {}): Promise<PaginatedResponse<Employee>> => {
    const { data } = await apiClient.get("/employees/", { params: filters });
    return data;
  },

  getEmployee: async (id: string): Promise<Employee> => {
    const { data } = await apiClient.get(`/employees/${id}/`);
    return data;
  },

  createEmployee: async (payload: Partial<Employee>): Promise<Employee> => {
    const { data } = await apiClient.post("/employees/", payload);
    return data;
  },

  updateEmployee: async (id: string, payload: Partial<Employee>): Promise<Employee> => {
    const { data } = await apiClient.patch(`/employees/${id}/`, payload);
    return data;
  },

  getDepartments: async (): Promise<PaginatedResponse<Department>> => {
    const { data } = await apiClient.get("/employees/departments/");
    return data;
  },

  getDesignations: async (): Promise<PaginatedResponse<Designation>> => {
    const { data } = await apiClient.get("/employees/designations/");
    return data;
  },
};
