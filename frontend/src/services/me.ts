/** Employee self-service (/api/v1/me/) — the same endpoints the mobile app uses. */

import apiClient from "./api-client";
import type { Announcement, ApiEnvelope, AttendanceRecord, Holiday, LeaveBalance, MonthlySummary } from "@/types";

export interface TodayState {
  date: string;
  is_working_day: boolean;
  holiday: string | null;
  on_leave: string | null;
  on_mission: boolean;
  work_from_home: boolean;
  attendance_exempt: boolean;
  shift: { name: string; start: string; end: string; grace_minutes: number | null };
  record: AttendanceRecord | null;
  checked_in: boolean;
  checked_out: boolean;
  can_check_in: boolean;
  can_check_out: boolean;
}

export interface HomeData {
  today: TodayState;
  month_summary: MonthlySummary;
  leave_balances: LeaveBalance[];
  pending_requests: number;
  unread_notifications: number;
  announcements: Announcement[];
  next_holiday: Holiday | null;
  celebrations: { type: string; date: string; employee_name: string; years: number | null }[];
  approvals_waiting: { leaves: number; requests: number } | null;
}

export const meService = {
  home: async (): Promise<HomeData> => (await apiClient.get<ApiEnvelope<HomeData>>("/me/home/")).data.data,
  attendance: async (params: Record<string, unknown> = {}) =>
    (await apiClient.get("/me/attendance/", { params })).data as { count: number; results: AttendanceRecord[] },
  summary: async (year: number, month: number): Promise<MonthlySummary> =>
    (await apiClient.get<ApiEnvelope<MonthlySummary>>("/me/attendance/summary/", { params: { year, month } })).data.data,
  balances: async (): Promise<LeaveBalance[]> =>
    (await apiClient.get<ApiEnvelope<LeaveBalance[]>>("/me/leave-balances/")).data.data,
  updateProfile: async (payload: Record<string, unknown>) => (await apiClient.patch("/me/", payload)).data,
};
