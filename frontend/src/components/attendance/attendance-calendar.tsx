"use client";

import React, { useState, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { 
  format, 
  addMonths, 
  subMonths, 
  startOfMonth, 
  endOfMonth, 
  eachDayOfInterval, 
  isSameMonth, 
  isSameDay, 
  startOfWeek, 
  endOfWeek,
  getDay
} from "date-fns";
import { attendanceService } from "@/services/attendance";
import { 
  ChevronLeft, 
  ChevronRight, 
  CheckCircle2, 
  Clock, 
  XCircle,
  AlertCircle
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useTranslations } from "next-intl";

// Note: Removed static labels from statusConfig as they need translation inside the component
const statusConfig = {
  PRESENT: {
    color: "bg-emerald-500/20 text-emerald-400 border-emerald-500/30",
    dot: "bg-emerald-500",
    labelKey: "present",
  },
  ABSENT: {
    color: "bg-red-500/20 text-red-400 border-red-500/30",
    dot: "bg-red-500",
    labelKey: "absent",
  },
  LATE: {
    color: "bg-amber-500/20 text-amber-400 border-amber-500/30",
    dot: "bg-amber-500",
    labelKey: "late",
  },
  HALF_DAY: {
    color: "bg-violet-500/20 text-violet-400 border-violet-500/30",
    dot: "bg-violet-500",
    labelKey: "halfDay",
  },
  ON_LEAVE: {
    color: "bg-sky-500/20 text-sky-400 border-sky-500/30",
    dot: "bg-sky-500",
    labelKey: "onLeave",
  },
  HOLIDAY: {
    color: "bg-blue-500/20 text-blue-400 border-blue-500/30",
    dot: "bg-blue-500",
    labelKey: "present", // Using present as fallback or add Holiday to Common if needed
  },
  WEEKEND: {
    color: "bg-slate-500/20 text-slate-400 border-slate-500/30",
    dot: "bg-slate-500",
    labelKey: "present", // Using present as fallback
  },
};

export function AttendanceCalendar() {
  const t = useTranslations("Attendance");
  const tCommon = useTranslations("Common");
  const [currentDate, setCurrentDate] = useState(new Date());

  const monthStart = startOfMonth(currentDate);
  const monthEnd = endOfMonth(monthStart);
  const startDate = startOfWeek(monthStart);
  const endDate = endOfWeek(monthEnd);

  const { data, isLoading } = useQuery({
    queryKey: ["attendance-calendar", format(currentDate, "yyyy-MM")],
    queryFn: () => 
      attendanceService.getRecords({
        from_date: format(monthStart, "yyyy-MM-dd"),
        to_date: format(monthEnd, "yyyy-MM-dd"),
        page_size: 100, // Ensure we get all records for the month
      }),
  });

  const records = data?.results || [];

  const calendarDays = useMemo(() => {
    return eachDayOfInterval({ start: startDate, end: endDate });
  }, [startDate, endDate]);

  const nextMonth = () => setCurrentDate(addMonths(currentDate, 1));
  const prevMonth = () => setCurrentDate(subMonths(currentDate, 1));

  return (
    <div className="rounded-2xl border border-white/[0.06] bg-slate-900/50 p-6 backdrop-blur-xl">
      {/* Header */}
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold text-white">{t("calendarTitle")}</h3>
          <p className="text-sm text-slate-400">{format(currentDate, "MMMM yyyy")}</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={prevMonth}
            className="rounded-lg border border-slate-700 p-2 text-slate-400 transition-colors hover:bg-slate-800"
          >
            <ChevronLeft className="h-5 w-5" />
          </button>
          <button
            onClick={nextMonth}
            className="rounded-lg border border-slate-700 p-2 text-slate-400 transition-colors hover:bg-slate-800"
          >
            <ChevronRight className="h-5 w-5" />
          </button>
        </div>
      </div>

      {/* Days of Week */}
      <div className="mb-2 grid grid-cols-7 gap-1">
        {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((day) => (
          <div key={day} className="text-center text-xs font-medium uppercase text-slate-500 py-2">
            {day}
          </div>
        ))}
      </div>

      {/* Calendar Grid */}
      <div className="grid grid-cols-7 gap-2">
        {calendarDays.map((day) => {
          const record = records.find((r) => isSameDay(new Date(r.date), day));
          const isCurrentMonth = isSameMonth(day, monthStart);
          const config = record ? statusConfig[record.status as keyof typeof statusConfig] : null;

          return (
            <div
              key={day.toISOString()}
              className={cn(
                "relative flex h-24 flex-col rounded-xl border p-2 transition-all",
                !isCurrentMonth ? "opacity-20 border-transparent" : "border-white/[0.03] bg-slate-950/20",
                config?.color,
                !record && isCurrentMonth && "hover:bg-slate-800/30"
              )}
            >
              <span className={cn(
                "text-sm font-medium",
                isCurrentMonth ? "text-slate-300" : "text-slate-600"
              )}>
                {format(day, "d")}
              </span>
              
              {record && (
                <div className="mt-auto flex flex-col gap-1">
                  <div className="flex items-center gap-1.5">
                    <div className={cn("h-1.5 w-1.5 rounded-full", config?.dot)} />
                    <span className="text-[10px] font-semibold uppercase tracking-wider">
                      {tCommon(config?.labelKey as any || "present")}
                    </span>
                  </div>
                  {record.first_check_in && (
                    <span className="text-[10px] text-slate-500">
                      In: {format(new Date(record.first_check_in), "HH:mm")}
                    </span>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Legend */}
      <div className="mt-8 flex flex-wrap items-center gap-6 border-t border-white/[0.03] pt-6">
        {Object.entries(statusConfig).map(([status, config]) => {
          if (status === "HOLIDAY" || status === "WEEKEND") return null;
          return (
            <div key={status} className="flex items-center gap-2">
              <div className={cn("h-3 w-3 rounded-full", config.dot)} />
              <span className="text-xs text-slate-400">{tCommon(config.labelKey as any)}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
