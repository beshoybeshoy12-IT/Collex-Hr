"use client";

import { type ColumnDef } from "@tanstack/react-table";
import type { AttendanceRecord, AttendanceStatus } from "@/types";
import { Badge } from "@/components/ui/badge";
import { formatDate, formatTime } from "@/lib/utils";

const statusConfig: Record<AttendanceStatus, { labelKey: string; variant: "success" | "danger" | "warning" | "info" | "neutral" }> = {
  PRESENT: { labelKey: "present", variant: "success" },
  ABSENT: { labelKey: "absent", variant: "danger" },
  LATE: { labelKey: "late", variant: "warning" },
  HALF_DAY: { labelKey: "halfDay", variant: "warning" },
  ON_LEAVE: { labelKey: "onLeave", variant: "info" },
  HOLIDAY: { labelKey: "present", variant: "neutral" },
  WEEKEND: { labelKey: "present", variant: "neutral" },
};

export const attendanceColumns = (t: any, tCommon: any): ColumnDef<AttendanceRecord>[] => [
  {
    accessorKey: "employee_code",
    header: t("employeeId"),
    cell: ({ row }) => (
      <span className="font-mono text-xs font-semibold text-violet-400">
        {row.getValue("employee_code")}
      </span>
    ),
  },
  {
    accessorKey: "employee_name",
    header: t("employeeName"),
    cell: ({ row }) => (
      <div className="flex items-center gap-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-violet-500/20 to-indigo-500/20 text-xs font-bold text-violet-300">
          {(row.getValue("employee_name") as string)?.charAt(0)}
        </div>
        <span className="font-medium text-white">
          {row.getValue("employee_name")}
        </span>
      </div>
    ),
  },
  {
    accessorKey: "date",
    header: tCommon("date"),
    cell: ({ row }) => (
      <span className="text-slate-400">{formatDate(row.getValue("date"))}</span>
    ),
  },
  {
    accessorKey: "first_check_in",
    header: t("checkIn"),
    cell: ({ row }) => {
      const value = row.getValue("first_check_in") as string | null;
      return (
        <span className={value ? "text-emerald-400" : "text-slate-600"}>
          {value ? formatTime(value) : "—"}
        </span>
      );
    },
  },
  {
    accessorKey: "last_check_out",
    header: t("checkOut"),
    cell: ({ row }) => {
      const value = row.getValue("last_check_out") as string | null;
      return (
        <span className={value ? "text-sky-400" : "text-slate-600"}>
          {value ? formatTime(value) : "—"}
        </span>
      );
    },
  },
  {
    accessorKey: "total_work_hours",
    header: t("workHours"),
    cell: ({ row }) => {
      const hours = row.getValue("total_work_hours") as number;
      return (
        <span className={hours >= 8 ? "text-emerald-400" : hours > 0 ? "text-amber-400" : "text-slate-600"}>
          {hours > 0 ? `${hours.toFixed(1)}h` : "—"}
        </span>
      );
    },
  },
  {
    accessorKey: "overtime_hours",
    header: t("overtime"),
    cell: ({ row }) => {
      const hours = row.getValue("overtime_hours") as number;
      return hours > 0 ? (
        <span className="text-violet-400">+{hours.toFixed(1)}h</span>
      ) : (
        <span className="text-slate-600">—</span>
      );
    },
  },
  {
    accessorKey: "status",
    header: tCommon("status"),
    cell: ({ row }) => {
      const status = row.getValue("status") as AttendanceStatus;
      const config = statusConfig[status];
      return <Badge variant={config.variant}>{tCommon(config.labelKey)}</Badge>;
    },
    filterFn: (row, id, value) => value.includes(row.getValue(id)),
  },
  {
    accessorKey: "is_late_entry",
    header: tCommon("late"),
    cell: ({ row }) => {
      const isLate = row.original.is_late_entry;
      const minutes = row.original.late_entry_minutes;
      return isLate ? (
        <span className="text-xs text-amber-400">+{minutes}min</span>
      ) : (
        <span className="text-slate-600">—</span>
      );
    },
  },
];
