"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { CalendarDays, Clock, Megaphone, PartyPopper, Smartphone, Timer, TrendingUp } from "lucide-react";
import { StatCard } from "./stat-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { EmptyState, LoadingRows, StatusBadge } from "@/components/common/page";
import { meService } from "@/services/me";
import { formatDate, formatTime, num } from "@/lib/utils";

export function EmployeeDashboard() {
  const t = useTranslations("App");
  const { data, isLoading, isError } = useQuery({ queryKey: ["me", "home"], queryFn: meService.home, refetchInterval: 60_000 });

  if (isLoading) return <LoadingRows rows={4} />;
  if (isError || !data) return <EmptyState message={t("noEmployeeProfile")} />;

  const { today, month_summary: m } = data;
  const rec = today.record;

  return (
    <div className="space-y-8">
      <Card className="border-violet-500/20 bg-gradient-to-br from-violet-600/15 to-indigo-600/5">
        <CardContent className="flex flex-col gap-6 p-6 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1">
            <p className="text-sm text-slate-400">{formatDate(today.date)} · {today.shift.name} ({formatTime(today.shift.start)} – {formatTime(today.shift.end)})</p>
            <h2 className="text-xl font-bold text-white">
              {today.holiday
                ? `${t("holidayToday")}: ${today.holiday}`
                : today.on_leave
                  ? `${t("onLeaveToday")}: ${today.on_leave}`
                  : !today.is_working_day
                    ? t("dayOff")
                    : today.checked_out
                      ? t("checkedOutMsg")
                      : today.checked_in
                        ? t("checkedInMsg")
                        : t("notCheckedInMsg")}
            </h2>
            <div className="flex flex-wrap gap-4 pt-2 text-sm text-slate-300">
              <span>{t("checkIn")}: <b className="text-emerald-400">{formatTime(rec?.first_check_in)}</b></span>
              <span>{t("checkOut")}: <b className="text-sky-400">{formatTime(rec?.last_check_out)}</b></span>
              {rec && <StatusBadge status={rec.status} />}
              {rec?.is_late_entry && <span className="text-amber-400">+{rec.late_entry_minutes} {t("minLate")}</span>}
            </div>
          </div>
          <div className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 p-4 text-sm text-slate-300">
            <Smartphone className="h-8 w-8 text-violet-400" />
            <p className="max-w-[16rem]">{t("punchFromApp")}</p>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title={t("presentDays")} value={`${m.present_days}/${m.working_days}`} subtitle={t("thisMonth")} icon={CalendarDays} color="emerald" />
        <StatCard title={t("lateCount")} value={m.late_count} subtitle={`${m.total_late_minutes} ${t("minutes")}`} icon={Clock} color="amber" />
        <StatCard title={t("absentDays")} value={m.absent_days} subtitle={t("thisMonth")} icon={Timer} color="rose" />
        <StatCard title={t("overtime")} value={`${num(m.total_overtime_hours).toFixed(1)}h`} subtitle={`${num(m.total_work_hours).toFixed(0)}h ${t("worked")}`} icon={TrendingUp} color="violet" />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{t("leaveBalances")}</CardTitle>
            <CardDescription>
              <Link href="/dashboard/leaves" className="text-violet-400 hover:underline">{t("requestLeave")} →</Link>
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.leave_balances.length === 0 ? (
              <EmptyState message={t("noBalances")} />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {data.leave_balances.map((b) => {
                  const total = num(b.total_allocated) + num(b.carried_forward);
                  const used = num(b.total_used);
                  return (
                    <div key={b.id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
                      <div className="mb-2 flex items-center justify-between text-sm">
                        <span className="font-medium text-white">{b.leave_type_name}</span>
                        <span className="text-slate-400">{num(b.total_remaining)} / {total}</span>
                      </div>
                      <Progress value={total ? (used / total) * 100 : 0} className="h-2 bg-white/5" />
                      {num(b.pending_days) > 0 && <p className="mt-2 text-xs text-amber-400">{num(b.pending_days)} {t("daysPending")}</p>}
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Megaphone className="h-4 w-4 text-violet-400" /> {t("announcements")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {data.announcements.length === 0 ? (
              <EmptyState message={t("noAnnouncements")} />
            ) : (
              data.announcements.map((a) => (
                <div key={a.id} className="border-b border-white/[0.04] pb-3 last:border-0">
                  <p className="font-medium text-white">{a.title}</p>
                  <p className="mt-1 line-clamp-3 text-sm text-slate-400">{a.body}</p>
                  <p className="mt-1 text-xs text-slate-600">{formatDate(a.publish_at)}</p>
                </div>
              ))
            )}
            {data.next_holiday && (
              <div className="flex items-center gap-3 rounded-xl bg-white/[0.03] p-3 text-sm">
                <PartyPopper className="h-5 w-5 text-pink-400" />
                <div>
                  <p className="text-white">{data.next_holiday.name}</p>
                  <p className="text-xs text-slate-500">{formatDate(data.next_holiday.date)}</p>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
