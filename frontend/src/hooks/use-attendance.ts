/**
 * TanStack Query hooks for attendance data.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { attendanceService, type AttendanceFilters } from "@/services/attendance";
import type { AttendanceRecord } from "@/types";

export const attendanceKeys = {
  all: ["attendance"] as const,
  lists: () => [...attendanceKeys.all, "list"] as const,
  list: (filters: AttendanceFilters) => [...attendanceKeys.lists(), filters] as const,
  details: () => [...attendanceKeys.all, "detail"] as const,
  detail: (id: string) => [...attendanceKeys.details(), id] as const,
  summary: (empId: string, year: number, month: number) =>
    [...attendanceKeys.all, "summary", empId, year, month] as const,
};

export function useAttendanceRecords(filters: AttendanceFilters = {}) {
  return useQuery({
    queryKey: attendanceKeys.list(filters),
    queryFn: () => attendanceService.getRecords(filters),
    staleTime: 30 * 1000, // 30 seconds
  });
}

export function useAttendanceRecord(id: string) {
  return useQuery({
    queryKey: attendanceKeys.detail(id),
    queryFn: () => attendanceService.getRecord(id),
    enabled: !!id,
  });
}

export function useMonthlySummary(empId: string, year: number, month: number) {
  return useQuery({
    queryKey: attendanceKeys.summary(empId, year, month),
    queryFn: () => attendanceService.getMonthlySummary(empId, year, month),
    enabled: !!empId && !!year && !!month,
  });
}

export function useUpdateAttendance() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<AttendanceRecord> }) =>
      attendanceService.updateRecord(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: attendanceKeys.all });
    },
  });
}
