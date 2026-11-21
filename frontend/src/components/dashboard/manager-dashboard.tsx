"use client";

import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/hooks/use-auth";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  CalendarCheck,
  Cake,
  FileWarning,
  Smartphone,
  UserCheck,
  UserX,
  Users,
  Wallet,
} from "lucide-react";
import { StatCard } from "./stat-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, LoadingRows, StatusBadge } from "@/components/common/page";
import { orgService } from "@/services/org";
import { formatCurrency, formatDate, monthName, formatTime } from "@/lib/utils";

const tooltipStyle = {
  // theme variables, so the tooltip follows light/dark mode
  backgroundColor: "color-mix(in oklab, var(--color-slate-900) 95%, transparent)",
  border: "1px solid color-mix(in oklab, var(--color-white) 8%, transparent)",
  borderRadius: "12px",
  color: "var(--color-slate-200)",
  fontSize: "13px",
};

// Hover band behind the hovered bar (Recharts defaults to a light grey block)
const barCursor = { fill: "color-mix(in oklab, var(--color-white) 4%, transparent)" };

/** Legend with proper spacing in both directions (Recharts' margins assume LTR). */
function ChartLegend({ payload }: { payload?: ReadonlyArray<{ value?: string | number; color?: string }> }) {
  return (
    <ul className="mt-3 flex flex-wrap items-center justify-center gap-x-5 gap-y-1.5 text-xs">
      {payload?.map((item) => (
        <li key={String(item.value)} className="flex items-center gap-1.5 text-slate-400">
          <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
          {item.value}
        </li>
      ))}
    </ul>
  );
}

const STATUS_COLORS: Record<string, string> = {
  PRESENT: "#10b981",
  LATE: "#f59e0b",
  ABSENT: "#ef4444",
  HALF_DAY: "#f97316",
  ON_LEAVE: "#3b82f6",
  ON_MISSION: "#06b6d4",
  HOLIDAY: "#64748b",
  WEEKEND: "#475569",
};

export function ManagerDashboard() {
  const t = useTranslations("App");
  const tStatus = useTranslations("Status");
  const { can } = useAuth();
  const { data, isLoading, isError } = useQuery({ queryKey: ["dashboard"], queryFn: orgService.dashboard, refetchInterval: 60_000 });

  if (isLoading) return <LoadingRows rows={4} />;
  if (isError || !data) return <EmptyState message={t("loadFailed")} />;

  const today = data.today;
  const rate = today.expected ? Math.round((today.checked_in / today.expected) * 100) : 0;
  const trend = data.attendance_trend.map((d) => ({ ...d, day: formatDate(d.date).slice(0, 6) }));
  const distribution = data.month_status_distribution
    .filter((d) => d.status !== "WEEKEND")
    .map((d) => ({ name: tStatus.has(d.status) ? tStatus(d.status) : d.status, value: d.count, color: STATUS_COLORS[d.status] ?? "#8b5cf6" }));
  const pending = data.pending_approvals.leaves + data.pending_approvals.requests;

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title={t("employees")} value={data.headcount.total} subtitle={`+${data.headcount.new_this_month} ${t("newThisMonth")}`} icon={Users} color="violet" />
        <StatCard
          title={t("checkedInToday")}
          value={today.is_working_day ? `${today.checked_in}/${today.expected}` : today.checked_in}
          subtitle={today.is_working_day ? `${rate}% ${t("attendanceRate")}` : t("dayOffForAll")}
          icon={UserCheck}
          color="emerald"
        />
        <StatCard title={t("lateToday")} value={today.late} subtitle={`${today.not_checked_in} ${t("notCheckedIn")}`} icon={AlertTriangle} color="amber" />
        <Link href="/dashboard/requests">
          <StatCard title={t("pendingApprovals")} value={pending} subtitle={`${data.pending_approvals.leaves} ${t("leavesWord")} · ${data.pending_approvals.requests} ${t("requestsWord")}`} icon={CalendarCheck} color="sky" />
        </Link>
      </div>

      {(data.payroll !== undefined || data.expiring_documents !== undefined || data.devices_pending_approval !== undefined) && (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
          {data.payroll !== undefined && (
            <StatCard
              title={t("lastPayroll")}
              value={data.payroll ? formatCurrency(data.payroll.total_net) : "—"}
              subtitle={data.payroll ? `${monthName(data.payroll.month)} ${data.payroll.year} · ${tStatus.has(data.payroll.status) ? tStatus(data.payroll.status) : data.payroll.status}` : t("noPayrollYet")}
              icon={Wallet}
              color="indigo"
            />
          )}
          {data.expiring_documents !== undefined && (
            <Link href="/dashboard/employees">
              <StatCard title={t("expiringDocuments")} value={data.expiring_documents ?? 0} subtitle={t("next30Days")} icon={FileWarning} color="rose" />
            </Link>
          )}
          {data.devices_pending_approval !== undefined && (
            <Link href="/dashboard/employees/phones">
              <StatCard title={t("devicesPending")} value={data.devices_pending_approval ?? 0} subtitle={t("phonesAwaitingApproval")} icon={Smartphone} color="amber" />
            </Link>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{t("attendanceTrend")}</CardTitle>
            <CardDescription>{t("last14Days")}</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trend} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="color-mix(in oklab, var(--color-white) 6%, transparent)" vertical={false} />
                  <XAxis dataKey="day" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} cursor={barCursor} />
                  <Legend content={<ChartLegend />} />
                  <Bar name={tStatus("PRESENT")} dataKey="present" stackId="a" fill="#10b981" />
                  <Bar name={tStatus("ON_LEAVE")} dataKey="on_leave" stackId="a" fill="#3b82f6" />
                  <Bar name={tStatus("ABSENT")} dataKey="absent" stackId="a" fill="#ef4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("monthDistribution")}</CardTitle>
            <CardDescription>{t("monthToDate")}</CardDescription>
          </CardHeader>
          <CardContent>
            {distribution.length === 0 ? (
              <EmptyState message={t("noData")} />
            ) : (
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={distribution} cx="50%" cy="45%" innerRadius="55%" outerRadius="85%" paddingAngle={3} dataKey="value" stroke="none">
                      {distribution.map((d) => (
                        <Cell key={d.name} fill={d.color} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend verticalAlign="bottom" content={<ChartLegend />} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{t("headcountByDepartment")}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.headcount.by_department} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="color-mix(in oklab, var(--color-white) 6%, transparent)" vertical={false} />
                  <XAxis dataKey="department" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} cursor={barCursor} />
                  <Bar dataKey="count" name={t("employees")} fill="#8b5cf6" radius={[6, 6, 0, 0]} maxBarSize={48} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Cake className="h-4 w-4 text-pink-400" /> {t("celebrations")}
            </CardTitle>
            <CardDescription>{t("next14Days")}</CardDescription>
          </CardHeader>
          <CardContent>
            {data.celebrations.length === 0 ? (
              <EmptyState message={t("noCelebrations")} />
            ) : (
              <ul className="space-y-3">
                {data.celebrations.map((c, i) => (
                  <li key={i} className="flex items-center justify-between text-sm">
                    <div>
                      <p className="font-medium text-white">{c.employee_name}</p>
                      <p className="text-xs text-slate-500">
                        {c.type === "birthday" ? t("birthday") : `${t("workAnniversary")} · ${c.years}`} · {c.department_name}
                      </p>
                    </div>
                    <span className="text-xs text-slate-400">{formatDate(c.date)}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {can("attendance.records.view", "team.members.view") && <TeamTodayCard />}
    </div>
  );
}

function TeamTodayCard() {
  const t = useTranslations("App");
  const { data, isLoading } = useQuery({ queryKey: ["team-today"], queryFn: orgService.teamToday, refetchInterval: 60_000 });
  const stateStatus: Record<string, string> = { present: "PRESENT", late: "LATE", on_leave: "ON_LEAVE", day_off: "WEEKEND" };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <UserX className="h-4 w-4 text-slate-400" /> {t("whoIsInToday")}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <LoadingRows />
        ) : !data || data.employees.length === 0 ? (
          <EmptyState message={t("noData")} />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-white/[0.06]">
            <table className="w-full text-sm">
              <thead className="bg-white/[0.02] text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3 text-start">{t("employee")}</th>
                  <th className="px-4 py-3 text-start">{t("department")}</th>
                  <th className="px-4 py-3 text-start">{t("checkIn")}</th>
                  <th className="px-4 py-3 text-start">{t("checkOut")}</th>
                  <th className="px-4 py-3 text-start">{t("status")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.04]">
                {data.employees.map((row) => (
                  <tr key={row.employee} className="text-slate-300">
                    <td className="px-4 py-2.5">
                      <p className="font-medium text-white">{row.employee_name}</p>
                      <p className="text-xs text-slate-500">{row.employee_code}</p>
                    </td>
                    <td className="px-4 py-2.5">{row.department_name}</td>
                    <td className="px-4 py-2.5">{formatTime(row.first_check_in)}</td>
                    <td className="px-4 py-2.5">{formatTime(row.last_check_out)}</td>
                    <td className="px-4 py-2.5">
                      {row.state === "not_checked_in" ? (
                        <span className="text-xs text-slate-500">{t("notCheckedIn")}</span>
                      ) : (
                        <StatusBadge status={stateStatus[row.state]} />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
