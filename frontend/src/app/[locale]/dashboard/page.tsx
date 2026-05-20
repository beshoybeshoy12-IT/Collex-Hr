"use client";

import { DashboardStats } from "@/components/dashboard/dashboard-stats";
import { AttendanceTable } from "@/components/dashboard/attendance-table";
import { useTranslations } from "next-intl";

export default function DashboardPage() {
  const t = useTranslations("Dashboard");

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">{t("title")}</h1>
        <p className="mt-1 text-sm text-slate-400">
          {t("welcome")}
        </p>
      </div>

      {/* Main Stats and Recharts Graphics */}
      <DashboardStats />

      {/* TanStack Data Table for Attendance */}
      <AttendanceTable />
    </div>
  );
}
