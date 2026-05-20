"use client";

import { cn } from "@/lib/utils";
import { type LucideIcon } from "lucide-react";

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  trend?: { value: number; isPositive: boolean };
  color: "violet" | "emerald" | "amber" | "rose" | "sky" | "indigo";
}

const colorMap = {
  violet: {
    bg: "from-violet-600/20 to-violet-800/10",
    icon: "bg-violet-500/20 text-violet-400",
    border: "border-violet-500/10",
    glow: "shadow-violet-500/5",
  },
  emerald: {
    bg: "from-emerald-600/20 to-emerald-800/10",
    icon: "bg-emerald-500/20 text-emerald-400",
    border: "border-emerald-500/10",
    glow: "shadow-emerald-500/5",
  },
  amber: {
    bg: "from-amber-600/20 to-amber-800/10",
    icon: "bg-amber-500/20 text-amber-400",
    border: "border-amber-500/10",
    glow: "shadow-amber-500/5",
  },
  rose: {
    bg: "from-rose-600/20 to-rose-800/10",
    icon: "bg-rose-500/20 text-rose-400",
    border: "border-rose-500/10",
    glow: "shadow-rose-500/5",
  },
  sky: {
    bg: "from-sky-600/20 to-sky-800/10",
    icon: "bg-sky-500/20 text-sky-400",
    border: "border-sky-500/10",
    glow: "shadow-sky-500/5",
  },
  indigo: {
    bg: "from-indigo-600/20 to-indigo-800/10",
    icon: "bg-indigo-500/20 text-indigo-400",
    border: "border-indigo-500/10",
    glow: "shadow-indigo-500/5",
  },
};

export function StatCard({ title, value, subtitle, icon: Icon, trend, color }: StatCardProps) {
  const colors = colorMap[color];

  return (
    <div
      className={cn(
        "group relative overflow-hidden rounded-2xl border bg-gradient-to-br backdrop-blur-xl p-6 transition-all duration-300 hover:scale-[1.02] hover:shadow-2xl",
        colors.bg,
        colors.border,
        colors.glow
      )}
    >
      {/* Ambient glow */}
      <div className="absolute -top-12 -right-12 h-32 w-32 rounded-full bg-gradient-to-br from-white/[0.03] to-transparent blur-2xl transition-all duration-500 group-hover:scale-150" />

      <div className="relative flex items-start justify-between">
        <div className="space-y-2">
          <p className="text-sm font-medium text-slate-400">{title}</p>
          <p className="text-3xl font-bold tracking-tight text-white">{value}</p>
          {subtitle && (
            <p className="text-xs text-slate-500">{subtitle}</p>
          )}
          {trend && (
            <div className="flex items-center gap-1 pt-1">
              <span
                className={cn(
                  "text-xs font-medium",
                  trend.isPositive ? "text-emerald-400" : "text-red-400"
                )}
              >
                {trend.isPositive ? "↑" : "↓"} {Math.abs(trend.value)}%
              </span>
              <span className="text-xs text-slate-500">vs last month</span>
            </div>
          )}
        </div>

        <div className={cn("rounded-xl p-3 transition-transform duration-300 group-hover:scale-110", colors.icon)}>
          <Icon className="h-6 w-6" />
        </div>
      </div>
    </div>
  );
}
