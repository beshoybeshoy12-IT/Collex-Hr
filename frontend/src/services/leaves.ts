import apiClient from "./api-client";
import type { LeaveRequest, PaginatedResponse } from "@/types";

export interface LeaveFilters {
  page?: number;
  page_size?: number;
  status?: string;
  employee?: string;
  leave_type?: string;
}

export const leaveService = {
  getRequests: async (filters: LeaveFilters = {}): Promise<PaginatedResponse<LeaveRequest>> => {
    const { data } = await apiClient.get("/leaves/", { params: filters });
    return data;
  },

  getRequest: async (id: string): Promise<LeaveRequest> => {
    const { data } = await apiClient.get(`/leaves/${id}/`);
    return data;
  },

  createRequest: async (payload: Partial<LeaveRequest>): Promise<LeaveRequest> => {
    const { data } = await apiClient.post("/leaves/", payload);
    return data;
  },

  approveRequest: async (id: string, remarks?: string): Promise<any> => {
    const { data } = await apiClient.post(`/leaves/${id}/approve/`, { remarks });
    return data;
  },

  rejectRequest: async (id: string, remarks?: string): Promise<any> => {
    const { data } = await apiClient.post(`/leaves/${id}/reject/`, { remarks });
    return data;
  },
};
