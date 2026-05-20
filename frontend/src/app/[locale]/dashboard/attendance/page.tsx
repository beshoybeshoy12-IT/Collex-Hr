"use client";

/**
 * Attendance Dashboard Page
 *
 * Displays:
 *  1. Stat cards (Present, Late, Absent, Avg Work Hours)
 *  2. Recharts visualizations (Trend, Status Donut)
 *  3. Full data table with search, sort, pagination, and status badges
 *
 * Data fetching: TanStack Query (useAttendanceRecords hook)
 * The demo includes sample data for immediate visual preview.
 */

import { useState } from "react";
import { StatCard } from "@/components/dashboard/stat-card";
import {
  AttendanceTrendChart,
  AttendanceStatusChart,
  DepartmentHeadcountChart,
} from "@/components/dashboard/attendance-charts";
import { attendanceColumns } from "@/components/dashboard/attendance-columns";
import { DataTable } from "@/components/ui/data-table";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { AttendanceRecord } from "@/types";
import {
  Users,
  Clock,
  AlertTriangle,
  Timer,
  Download,
  RefreshCw,
  CalendarDays,
} from "lucide-react";
import { useTranslations } from "next-intl";

// ─── Sample Data (replaced by TanStack Query in production) ──────────────────

const sampleAttendanceData: AttendanceRecord[] = [
  {
    id: "1", employee: "e1", employee_name: "Ahmed Hassan", employee_code: "EMP-0001",
    date: "2026-05-10", first_check_in: "2026-05-10T08:55:00Z", last_check_out: "2026-05-10T17:10:00Z",
    total_break_minutes: 60, total_work_hours: 7.25, overtime_hours: 0, status: "PRESENT",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "", is_manually_adjusted: false,
  },
  {
    id: "2", employee: "e2", employee_name: "Sara Mohamed", employee_code: "EMP-0002",
    date: "2026-05-10", first_check_in: "2026-05-10T09:32:00Z", last_check_out: "2026-05-10T17:05:00Z",
    total_break_minutes: 45, total_work_hours: 6.8, overtime_hours: 0, status: "LATE",
    is_late_entry: true, late_entry_minutes: 32, is_early_exit: false, early_exit_minutes: 0,
    remarks: "Late arrival: 32 minutes after grace period.", is_manually_adjusted: false,
  },
  {
    id: "3", employee: "e3", employee_name: "Omar Khalil", employee_code: "EMP-0003",
    date: "2026-05-10", first_check_in: null, last_check_out: null,
    total_break_minutes: 0, total_work_hours: 0, overtime_hours: 0, status: "ABSENT",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "Auto-marked absent", is_manually_adjusted: false,
  },
  {
    id: "4", employee: "e4", employee_name: "Fatima Ali", employee_code: "EMP-0004",
    date: "2026-05-10", first_check_in: "2026-05-10T08:45:00Z", last_check_out: "2026-05-10T18:30:00Z",
    total_break_minutes: 60, total_work_hours: 8.75, overtime_hours: 0.75, status: "PRESENT",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "", is_manually_adjusted: false,
  },
  {
    id: "5", employee: "e5", employee_name: "Youssef Nabil", employee_code: "EMP-0005",
    date: "2026-05-10", first_check_in: null, last_check_out: null,
    total_break_minutes: 0, total_work_hours: 0, overtime_hours: 0, status: "ON_LEAVE",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "Annual leave approved", is_manually_adjusted: false,
  },
  {
    id: "6", employee: "e6", employee_name: "Layla Ibrahim", employee_code: "EMP-0006",
    date: "2026-05-10", first_check_in: "2026-05-10T08:50:00Z", last_check_out: "2026-05-10T17:00:00Z",
    total_break_minutes: 60, total_work_hours: 7.17, overtime_hours: 0, status: "PRESENT",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "", is_manually_adjusted: false,
  },
  {
    id: "7", employee: "e7", employee_name: "Khaled Mansour", employee_code: "EMP-0007",
    date: "2026-05-10", first_check_in: "2026-05-10T09:20:00Z", last_check_out: "2026-05-10T14:00:00Z",
    total_break_minutes: 30, total_work_hours: 4.17, overtime_hours: 0, status: "HALF_DAY",
    is_late_entry: true, late_entry_minutes: 20, is_early_exit: true, early_exit_minutes: 180,
    remarks: "Left early for medical appointment", is_manually_adjusted: true,
  },
  {
    id: "8", employee: "e8", employee_name: "Nour El-Din", employee_code: "EMP-0008",
    date: "2026-05-10", first_check_in: "2026-05-10T07:30:00Z", last_check_out: "2026-05-10T19:00:00Z",
    total_break_minutes: 60, total_work_hours: 10.5, overtime_hours: 2.5, status: "PRESENT",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "", is_manually_adjusted: false,
  },
  {
    id: "9", employee: "e9", employee_name: "Amira Saeed", employee_code: "EMP-0009",
    date: "2026-05-10", first_check_in: "2026-05-10T08:58:00Z", last_check_out: "2026-05-10T17:15:00Z",
    total_break_minutes: 55, total_work_hours: 7.37, overtime_hours: 0, status: "PRESENT",
    is_late_entry: false, late_entry_minutes: 0, is_early_exit: false, early_exit_minutes: 0,
    remarks: "", is_manually_adjusted: false,
  },
  {
    id: "10", employee: "e10", employee_name: "Tamer Reda", employee_code: "EMP-0010",
    date: "2026-05-10", first_check_in: "2026-05-10T10:05:00Z", last_check_out: "2026-05-10T16:45:00Z",
    total_break_minutes: 60, total_work_hours: 5.67, overtime_hours: 0, status: "LATE",
    is_late_entry: true, late_entry_minutes: 65, is_early_exit: true, early_exit_minutes: 15,
    remarks: "Late arrival: 65 minutes after grace period.", is_manually_adjusted: false,
  },
];

export default function AttendanceDashboardPage() {
  const t = useTranslations("Attendance");
  const tCommon = useTranslations("Common");
  const [isRefreshing, setIsRefreshing] = useState(false);

  // In production, replace with:
  // const { data, isLoading, refetch } = useAttendanceRecords({ page_size: 25 });
  const data = sampleAttendanceData;
  const isLoading = false;

  const presentCount = data.filter((r) => r.status === "PRESENT").length;
  const lateCount = data.filter((r) => r.status === "LATE").length;
  const absentCount = data.filter((r) => r.status === "ABSENT").length;
  const avgHours = data.filter((r) => r.total_work_hours > 0).length > 0
    ? (data.reduce((sum, r) => sum + r.total_work_hours, 0) /
       data.filter((r) => r.total_work_hours > 0).length).toFixed(1)
    : "0";

  const handleRefresh = () => {
    setIsRefreshing(true);
    setTimeout(() => setIsRefreshing(false), 1500);
  };

  return (
    <div className="space-y-8">
      {/* ─── Page Header ──────────────────────────────────────────────── */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-violet-500/15 p-2.5">
              <Clock className="h-6 w-6 text-violet-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white">{t("dashboardTitle")}</h1>
              <p className="text-sm text-slate-400">
                {t("dashboardSubtitle")}
              </p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="info" className="px-3 py-1">
            <CalendarDays className="mr-1.5 h-3 w-3" />
            May 10, 2026
          </Badge>
          <Button
            variant="outline"
            size="sm"
            onClick={handleRefresh}
            className={isRefreshing ? "animate-pulse" : ""}
          >
            <RefreshCw className={`me-2 h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
            {t("sync")}
          </Button>
          <Button variant="outline" size="sm">
            <Download className="me-2 h-3.5 w-3.5" />
            {tCommon("export")}
          </Button>
        </div>
      </div>

      {/* ─── Stat Cards ───────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title={t("presentToday")}
          value={presentCount}
          subtitle={`${((presentCount / data.length) * 100).toFixed(0)}% ${t("attendanceRate")}`}
          icon={Users}
          color="emerald"
          trend={{ value: 3.2, isPositive: true }}
        />
        <StatCard
          title={t("lateArrivals")}
          value={lateCount}
          subtitle={t("gracePeriod")}
          icon={AlertTriangle}
          color="amber"
          trend={{ value: 8.5, isPositive: false }}
        />
        <StatCard
          title={t("absentToday")}
          value={absentCount}
          subtitle={t("autoMarked")}
          icon={Clock}
          color="rose"
        />
        <StatCard
          title={t("avgWorkHours")}
          value={`${avgHours}h`}
          subtitle={t("excludingBreaks")}
          icon={Timer}
          color="violet"
          trend={{ value: 1.5, isPositive: true }}
        />
      </div>

      {/* ─── Charts ───────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <AttendanceTrendChart />
        </div>
        <AttendanceStatusChart />
      </div>

      {/* ─── Data Table ───────────────────────────────────────────────── */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>{t("attendanceRecords")}</CardTitle>
              <p className="mt-1 text-sm text-slate-400">
                {t("logsDesc")}
              </p>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={attendanceColumns(t, tCommon)}
            data={data}
            searchPlaceholder={t("searchBy")}
            pageSize={10}
            isLoading={isLoading}
          />
        </CardContent>
      </Card>

      {/* ─── Department Headcount ─────────────────────────────────────── */}
      <DepartmentHeadcountChart />
    </div>
  );
}
