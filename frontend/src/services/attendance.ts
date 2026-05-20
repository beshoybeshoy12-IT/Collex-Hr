/**
 * Attendance API service — wraps all attendance endpoints.
 */

import apiClient from "./api-client";
import type { AttendanceRecord, MonthlySummary, PaginatedResponse } from "@/types";

export interface AttendanceFilters {
  page?: number;
  page_size?: number;
  status?: string;
  employee?: string;
  department?: string;
  date?: string;
  from_date?: string;
  to_date?: string;
  is_late_entry?: boolean;
  ordering?: string;
  search?: string;
}

export const attendanceService = {
  getRecords: async (filters: AttendanceFilters = {}): Promise<PaginatedResponse<AttendanceRecord>> => {
    const { data } = await apiClient.get("/attendance/", { params: filters });
    return data;
  },

  getRecord: async (id: string): Promise<AttendanceRecord> => {
    const { data } = await apiClient.get(`/attendance/${id}/`);
    return data;
  },

  getMonthlySummary: async (empId: string, year: number, month: number): Promise<MonthlySummary> => {
    const { data } = await apiClient.get(`/attendance/monthly-summary/${empId}/${year}/${month}/`);
    return data.data;
  },

  updateRecord: async (id: string, payload: Partial<AttendanceRecord>): Promise<AttendanceRecord> => {
    const { data } = await apiClient.patch(`/attendance/${id}/`, payload);
    return data;
  },
};
