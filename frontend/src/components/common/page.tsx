"use client";

import { type LucideIcon, Inbox } from "lucide-react";
import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export function PageHeader({
  title,
  subtitle,
  icon: Icon,
  actions,
}: {
  title: string;
  subtitle?: string;
  icon?: LucideIcon;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-3">
        {Icon && (
          <div className="rounded-xl bg-violet-500/15 p-2.5">
            <Icon className="h-6 w-6 text-violet-400" />
          </div>
        )}
        <div>
          <h1 className="text-2xl font-bold text-white">{title}</h1>
          {subtitle && <p className="mt-1 text-sm text-slate-400">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

/** Title strip at the top of a tab / page section: icon, title, help text and actions. */
export function SectionHeader({
  title,
  description,
  icon: Icon,
  actions,
  className,
}: {
  title: string;
  description?: string;
  icon?: LucideIcon;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col gap-4 rounded-2xl border border-white/[0.06] bg-slate-900/40 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5",
        className
      )}
    >
      <div className="flex min-w-0 items-start gap-3">
        {Icon && (
          <div className="shrink-0 rounded-xl bg-violet-500/10 p-2.5 ring-1 ring-violet-500/20">
            <Icon className="h-5 w-5 text-violet-400" />
          </div>
        )}
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white">{title}</h2>
          {description && <p className="mt-1 max-w-3xl text-sm leading-relaxed text-slate-400">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({ message, className }: { message: string; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center rounded-xl border border-dashed border-white/10 p-10 text-center", className)}>
      <Inbox className="mb-2 h-8 w-8 text-slate-600" />
      <p className="text-sm text-slate-500">{message}</p>
    </div>
  );
}

export function LoadingRows({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-16 w-full animate-pulse rounded-xl bg-white/[0.04]" />
      ))}
    </div>
  );
}

type Variant = "success" | "warning" | "danger" | "info" | "neutral" | "default";

const STATUS_VARIANT: Record<string, Variant> = {
  // workflow
  PENDING: "warning",
  MANAGER_APPROVED: "info",
  APPROVED: "success",
  REJECTED: "danger",
  CANCELLED: "neutral",
  // attendance
  PRESENT: "success",
  LATE: "warning",
  ABSENT: "danger",
  HALF_DAY: "warning",
  ON_LEAVE: "info",
  ON_MISSION: "info",
  HOLIDAY: "neutral",
  WEEKEND: "neutral",
  // payroll
  DRAFT: "neutral",
  PROCESSING: "warning",
  COMPLETED: "info",
  PAID: "success",
  // devices / employment / assets
  ONLINE: "success",
  OFFLINE: "neutral",
  SYNCING: "warning",
  ERROR: "danger",
  BLOCKED: "danger",
  ACTIVE: "success",
  PROBATION: "warning",
  SUSPENDED: "danger",
  TERMINATED: "danger",
  RESIGNED: "neutral",
  AVAILABLE: "success",
  ASSIGNED: "info",
  IN_MAINTENANCE: "warning",
  RETIRED: "neutral",
  ACCEPTED: "success",
  // administrative actions
  OPEN: "warning",
  CLOSED: "info",
};

/** Badge for any backend enum status, with a translated label from the "Status" namespace. */
export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const t = useTranslations("Status");
  const label = t.has(status) ? t(status) : status.replaceAll("_", " ");
  return (
    <Badge variant={STATUS_VARIANT[status] ?? "neutral"} className={className}>
      {label}
    </Badge>
  );
}
