"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { Ban, CalendarRange, CheckCircle2, FileSpreadsheet, Loader2, Play, Wallet } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader, StatusBadge } from "@/components/common/page";
import { Card, CardContent } from "@/components/ui/card";
import { ExportButtons, PeriodExport } from "@/components/common/download-buttons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError } from "@/components/ui/form";
import { payrollService } from "@/services/payroll";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, formatCurrency, monthName } from "@/lib/utils";
import type { PayrollRun } from "@/types";

const STEPS = ["COMPLETED", "APPROVED", "PAID"] as const;

/** مسيرات الرواتب: prepare → approve (Super Admin) → pay. */
export function RunsTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { can } = useAuth();
  const manage = can("payroll.runs.prepare");
  const locale = useLocale();
  const [generateOpen, setGenerateOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["payroll-runs"], queryFn: payrollService.getRuns });

  const act = useMutation({
    mutationFn: ({ run, action }: { run: PayrollRun; action: "approve" | "markPaid" | "cancel" }) => payrollService[action](run.id),
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["payroll-runs"] });
      qc.invalidateQueries({ queryKey: ["payslips"] });
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  const runs = data?.results ?? [];
  const latest = runs.find((r) => r.status !== "CANCELLED");

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={CalendarRange}
        title={t("payrollRuns")}
        description={t("payrollRunsHelp")}
        actions={manage && <Button onClick={() => setGenerateOpen(true)}><Play className="h-4 w-4" /> {t("generatePayroll")}</Button>}
      />
      <PeriodExport
        label={t("payrollPeriodReport")}
        kind="month"
        initialFrom={`${new Date().getFullYear()}-01`}
        initialTo={`${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, "0")}`}
        onExport={(from, to, output) => payrollService.periodReport(from, to, output, locale)}
      />
      {latest && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Kpi label={t("kpiGross", { month: `${monthName(latest.month)} ${latest.year}` })} value={formatCurrency(latest.total_gross)} />
          <Kpi label={t("deductions")} value={formatCurrency(latest.total_deductions)} tone="text-red-300" />
          <Kpi label={t("net")} value={formatCurrency(latest.total_net)} tone="text-emerald-400" />
          <Kpi label={t("employerCost")} value={formatCurrency(latest.total_employer_cost ?? 0)} hint={t("employerCostHint")} />
        </div>
      )}
      <FormError message={error} />
      {isLoading ? (
        <LoadingRows />
      ) : runs.length === 0 ? (
        <EmptyState message={t("noPayrollYet")} />
      ) : (
        <div className="space-y-3">
          {runs.map((run) => (
            <Card key={run.id}>
              <CardContent className="flex flex-col gap-4 p-5 xl:flex-row xl:items-center xl:justify-between">
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <p className="text-lg font-semibold text-white">{monthName(run.month)} {run.year}</p>
                    <StatusBadge status={run.status} />
                    <span className="text-sm text-slate-400">{run.employee_count} {t("employeesWord")}</span>
                  </div>
                  {run.status !== "CANCELLED" && <Steps status={run.status} />}
                  <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-400">
                    <span>{t("gross")} <b className="font-medium text-slate-200">{formatCurrency(run.total_gross)}</b></span>
                    <span>{t("deductions")} <b className="font-medium text-red-300">{formatCurrency(run.total_deductions)}</b></span>
                    <span>{t("net")} <b className="font-semibold text-emerald-400">{formatCurrency(run.total_net)}</b></span>
                  </div>
                  {!!run.errors?.length && (
                    <details className="text-xs text-amber-400">
                      <summary className="cursor-pointer">{run.errors.length} {t("employeesSkipped")}</summary>
                      <ul className="mt-1 list-inside list-disc text-slate-400">
                        {run.errors.map((e) => <li key={e.employee}>{e.employee}: {e.error}</li>)}
                      </ul>
                    </details>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <ExportButtons onExport={(output) => payrollService.exportRunReport(run, output, locale)} />
                  <Button size="sm" variant="outline" onClick={() => payrollService.exportRun(run)}>
                    <FileSpreadsheet className="h-3.5 w-3.5" /> {t("bankExport")}
                  </Button>
                  {run.status === "COMPLETED" && can("payroll.runs.approve") && (
                    <Button size="sm" onClick={() => act.mutate({ run, action: "approve" })}>
                      <CheckCircle2 className="h-3.5 w-3.5" /> {t("approve")}
                    </Button>
                  )}
                  {run.status === "APPROVED" && manage && (
                    <Button size="sm" onClick={() => window.confirm(t("confirmMarkPaid")) && act.mutate({ run, action: "markPaid" })}>
                      <Wallet className="h-3.5 w-3.5" /> {t("markPaid")}
                    </Button>
                  )}
                  {!["PAID", "CANCELLED"].includes(run.status) && manage && (
                    <Button size="sm" variant="outline" className="hover:text-red-400" onClick={() => window.confirm(t("confirmCancelPayroll")) && act.mutate({ run, action: "cancel" })}>
                      <Ban className="h-3.5 w-3.5" /> {t("cancel")}
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {!can("payroll.runs.approve") && <p className="text-xs text-slate-500">{t("approvalByPermission")}</p>}
      {generateOpen && <GenerateDialog onClose={() => setGenerateOpen(false)} />}
    </div>
  );
}

function Kpi({ label, value, tone, hint }: { label: string; value: string; tone?: string; hint?: string }) {
  return (
    <div className="rounded-2xl border border-white/[0.06] bg-slate-900/40 p-4" title={hint}>
      <p className="text-xs text-slate-400">{label}</p>
      <p className={cn("mt-1 text-xl font-bold tabular-nums text-white", tone)}>{value}</p>
    </div>
  );
}

function Steps({ status }: { status: PayrollRun["status"] }) {
  const t = useTranslations("App");
  const reached = STEPS.indexOf(status as (typeof STEPS)[number]);
  return (
    <ol className="flex flex-wrap items-center gap-2 text-xs">
      {STEPS.map((step, i) => (
        <li key={step} className="flex items-center gap-2">
          <span
            className={cn(
              "flex items-center gap-1.5 rounded-full px-2.5 py-1",
              i <= reached ? "bg-violet-500/15 text-violet-200" : "bg-white/[0.03] text-slate-500"
            )}
          >
            <span className={cn("h-1.5 w-1.5 rounded-full", i <= reached ? "bg-violet-400" : "bg-slate-600")} />
            {t(`runStep_${step}`)}
          </span>
          {i < STEPS.length - 1 && <span className="h-px w-4 bg-white/10" />}
        </li>
      ))}
    </ol>
  );
}

function GenerateDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const now = new Date();
  const [month, setMonth] = useState(`${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`);
  const [regenerate, setRegenerate] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mutation = useMutation({
    mutationFn: () => {
      const [y, m] = month.split("-").map(Number);
      return payrollService.generate(y, m, regenerate);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["payroll-runs"] });
      qc.invalidateQueries({ queryKey: ["payslips"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("generatePayroll")} description={t("generatePayrollHint")}>
        <div className="space-y-4">
          <FormError message={error} />
          <Field label={t("month")}><Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></Field>
          <Checkbox label={t("regenerate")} checked={regenerate} onChange={(e) => setRegenerate(e.target.checked)} />
          <Button className="w-full" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
            {mutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />} {t("generate")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
