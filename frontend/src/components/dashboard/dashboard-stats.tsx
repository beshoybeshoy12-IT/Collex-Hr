"use client";

import { useTranslations } from "next-intl";
import { useFilterStore } from "@/store/filter-store";
import { Users, DollarSign, CalendarCheck } from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend
} from "recharts";
import { StatCard } from "./stat-card";

const attendanceTrendsData = [
  { name: "Mon", present: 220, absent: 15, late: 13 },
  { name: "Tue", present: 230, absent: 8, late: 10 },
  { name: "Wed", present: 215, absent: 20, late: 13 },
  { name: "Thu", present: 235, absent: 5, late: 8 },
  { name: "Fri", present: 240, absent: 3, late: 5 },
  { name: "Sat", present: 180, absent: 50, late: 18 },
  { name: "Sun", present: 190, absent: 40, late: 18 },
];

const distributionData = [
  { name: "Present", value: 215 },
  { name: "Absent", value: 15 },
  { name: "Late", value: 10 },
  { name: "On Leave", value: 8 },
];

const COLORS = ["#10b981", "#ef4444", "#f59e0b", "#3b82f6"];

export function DashboardStats() {
  const departmentFilter = useFilterStore((state) => state.department);
  const t = useTranslations("Dashboard");
  
  return (
    <div className="space-y-8">
      {/* Stat Cards */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          title={t("totalEmployees")}
          value={248}
          subtitle={t("activeHeadcount")}
          icon={Users}
          color="violet"
        />
        <StatCard
          title={t("payrollCost")}
          value="$142,500"
          subtitle={t("estimatedMonth")}
          icon={DollarSign}
          color="emerald"
        />
        <StatCard
          title={t("leaveRequests")}
          value={14}
          subtitle={t("requiresHrApproval")}
          icon={CalendarCheck}
          color="amber"
        />
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Bar Chart: Attendance Trends */}
        <div className="rounded-2xl border border-white/[0.06] bg-slate-900/50 p-6 backdrop-blur-xl">
          <h3 className="text-lg font-semibold text-white mb-6">
            {t("attendanceTrends")}
            {departmentFilter && <span className="mx-2 text-sm font-normal text-slate-400">({departmentFilter})</span>}
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={attendanceTrendsData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
                <YAxis stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
                <Tooltip 
                  contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #1e293b", borderRadius: "8px" }}
                  itemStyle={{ color: "#f8fafc" }}
                />
                <Bar dataKey="present" stackId="a" fill="#10b981" radius={[0, 0, 4, 4]} />
                <Bar dataKey="late" stackId="a" fill="#f59e0b" />
                <Bar dataKey="absent" stackId="a" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Pie Chart: Today's Distribution */}
        <div className="rounded-2xl border border-white/[0.06] bg-slate-900/50 p-6 backdrop-blur-xl">
          <h3 className="text-lg font-semibold text-white mb-6">{t("todaysDistribution")}</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={distributionData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={5}
                  dataKey="value"
                  stroke="none"
                >
                  {distributionData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #1e293b", borderRadius: "8px" }}
                  itemStyle={{ color: "#f8fafc" }}
                />
                <Legend verticalAlign="bottom" height={36} iconType="circle" />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
