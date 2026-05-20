"use client";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { useTranslations } from "next-intl";

// ─── Weekly Attendance Trend ─────────────────────────────────────────────────

const weeklyData = [
  { day: "Mon", present: 210, late: 12, absent: 26 },
  { day: "Tue", present: 225, late: 8, absent: 15 },
  { day: "Wed", present: 218, late: 15, absent: 15 },
  { day: "Thu", present: 230, late: 6, absent: 12 },
  { day: "Fri", present: 205, late: 18, absent: 25 },
  { day: "Sat", present: 45, late: 2, absent: 1 },
  { day: "Sun", present: 0, late: 0, absent: 0 },
];

export function AttendanceTrendChart() {
  const t = useTranslations("Attendance");
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("weeklyTrendTitle")}</CardTitle>
        <CardDescription>{t("weeklyTrendDesc")}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={weeklyData} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
              <defs>
                <linearGradient id="gradPresent" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="gradLate" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="gradAbsent" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
              <XAxis dataKey="day" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              <YAxis stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "rgba(15, 23, 42, 0.95)",
                  border: "1px solid rgba(255,255,255,0.06)",
                  borderRadius: "12px",
                  backdropFilter: "blur(20px)",
                  color: "#e2e8f0",
                  fontSize: "13px",
                }}
              />
              <Area type="monotone" dataKey="present" stroke="#8b5cf6" fill="url(#gradPresent)" strokeWidth={2} />
              <Area type="monotone" dataKey="late" stroke="#f59e0b" fill="url(#gradLate)" strokeWidth={2} />
              <Area type="monotone" dataKey="absent" stroke="#ef4444" fill="url(#gradAbsent)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

// ─── Department Headcount Bar Chart ──────────────────────────────────────────

const departmentData = [
  { dept: "Engineering", count: 65 },
  { dept: "Marketing", count: 32 },
  { dept: "Sales", count: 45 },
  { dept: "Finance", count: 22 },
  { dept: "HR", count: 15 },
  { dept: "Operations", count: 38 },
  { dept: "Design", count: 18 },
  { dept: "Legal", count: 13 },
];

export function DepartmentHeadcountChart() {
  const t = useTranslations("Attendance");
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("deptHeadcountTitle")}</CardTitle>
        <CardDescription>{t("deptHeadcountDesc")}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={departmentData} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
              <XAxis dataKey="dept" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} angle={-20} textAnchor="end" />
              <YAxis stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "rgba(15, 23, 42, 0.95)",
                  border: "1px solid rgba(255,255,255,0.06)",
                  borderRadius: "12px",
                  color: "#e2e8f0",
                  fontSize: "13px",
                }}
              />
              <Bar dataKey="count" radius={[6, 6, 0, 0]} maxBarSize={40}>
                {departmentData.map((_, index) => (
                  <Cell
                    key={`cell-${index}`}
                    fill={`hsl(${260 + index * 15}, 70%, ${55 + index * 3}%)`}
                    fillOpacity={0.8}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

// ─── Attendance Status Pie Chart ─────────────────────────────────────────────

const statusData = [
  { name: "Present", value: 215, color: "#8b5cf6" },
  { name: "Late", value: 12, color: "#f59e0b" },
  { name: "Absent", value: 8, color: "#ef4444" },
  { name: "On Leave", value: 10, color: "#06b6d4" },
  { name: "Half Day", value: 3, color: "#f97316" },
];

export function AttendanceStatusChart() {
  const t = useTranslations("Attendance");
  const tCommon = useTranslations("Common");
  
  // Translate status data on the fly
  const translatedStatusData = statusData.map(item => {
    let key = "";
    if (item.name === "Present") key = "present";
    else if (item.name === "Late") key = "late";
    else if (item.name === "Absent") key = "absent";
    else if (item.name === "On Leave") key = "onLeave";
    else if (item.name === "Half Day") key = "halfDay";
    return { ...item, name: key ? tCommon(key as any) : item.name };
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("todaysStatusTitle")}</CardTitle>
        <CardDescription>{t("todaysStatusDesc")}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={translatedStatusData}
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={100}
                paddingAngle={4}
                dataKey="value"
                stroke="none"
              >
                {translatedStatusData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} fillOpacity={0.85} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: "rgba(15, 23, 42, 0.95)",
                  border: "1px solid rgba(255,255,255,0.06)",
                  borderRadius: "12px",
                  color: "#e2e8f0",
                  fontSize: "13px",
                }}
              />
              <Legend
                verticalAlign="bottom"
                iconType="circle"
                iconSize={8}
                formatter={(value: string) => (
                  <span style={{ color: "#94a3b8", fontSize: "12px" }}>{value}</span>
                )}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}
