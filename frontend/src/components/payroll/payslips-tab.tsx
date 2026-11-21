"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Download, FileText, Loader2 } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { payrollService } from "@/services/payroll";
import { formatCurrency, monthName, num } from "@/lib/utils";
import type { Payslip } from "@/types";

/** HR: every payslip, filterable by run. */
export function AllPayslipsTab() {
  const t = useTranslations("App");
  const [page, setPage] = useState(1);
  const [runId, setRunId] = useState("");
  const { data: runs } = useQuery({ queryKey: ["payroll-runs"], queryFn: payrollService.getRuns });
  const { data, isLoading } = useQuery({
    queryKey: ["payslips", page, runId],
    queryFn: () => payrollService.getPayslips({ page, page_size: 25, payroll_run: runId || undefined }),
  });
  const columns: Column<Payslip>[] = [
    { key: "emp", header: t("employee"), render: (p) => <div><p className="font-medium text-white">{p.employee_name}</p><p className="text-xs text-slate-500">{p.employee_code}</p></div> },
    { key: "period", header: t("period"), render: (p) => `${monthName(p.month)} ${p.year}` },
    { key: "policy", header: t("policy"), render: (p) => <span className="text-xs text-slate-400">{p.policy_name || "—"}</span> },
    { key: "gross", header: t("gross"), render: (p) => formatCurrency(p.gross_salary) },
    { key: "ins", header: t("insuranceShort"), render: (p) => formatCurrency(p.insurance_employee) },
    { key: "ded", header: t("deductions"), render: (p) => formatCurrency(num(p.total_deductions) + num(p.total_tax)) },
    { key: "net", header: t("net"), render: (p) => <span className="font-semibold text-emerald-400">{formatCurrency(p.net_salary)}</span> },
    { key: "pdf", header: "", render: (p) => <DownloadButton slip={p} /> },
  ];
  return (
    <div className="space-y-5">
      <SectionHeader
        icon={FileText}
        title={t("allPayslips")}
        description={t("allPayslipsHelp")}
        actions={
          <Select className="w-52" value={runId} onChange={(e) => { setRunId(e.target.value); setPage(1); }}>
            <option value="">{t("allRuns")}</option>
            {runs?.results.map((r) => <option key={r.id} value={r.id}>{monthName(r.month)} {r.year}</option>)}
          </Select>
        }
      />
      <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={25} onPageChange={setPage} isLoading={isLoading} emptyMessage={t("noPayslips")} />
    </div>
  );
}

/** The signed-in employee's own approved payslips. */
export function MyPayslipsTab() {
  const t = useTranslations("App");
  const { data, isLoading } = useQuery({ queryKey: ["payslips", "mine"], queryFn: payrollService.getMyPayslips });
  if (isLoading) return <LoadingRows />;
  if (!data?.results.length) return <EmptyState message={t("noPayslips")} />;
  return (
    <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
      {data.results.map((p) => {
        const earnings = p.line_items.filter((li) => li.component_type === "EARNING");
        const deductions = p.line_items.filter((li) => li.component_type !== "EARNING");
        return (
          <Card key={p.id}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>{monthName(p.month)} {p.year}</CardTitle>
              <DownloadButton slip={p} />
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <Lines title={t("earnings")} items={earnings} positive />
              <Lines title={t("deductions")} items={deductions} />
              <div className="flex justify-between border-t border-white/10 pt-3 text-base font-semibold text-white">
                <span>{t("net")}</span>
                <span className="text-emerald-400">{formatCurrency(p.net_salary)}</span>
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}

function Lines({ title, items, positive }: { title: string; items: Payslip["line_items"]; positive?: boolean }) {
  if (!items.length) return null;
  return (
    <div className="space-y-1.5">
      <p className="text-xs font-medium text-slate-500">{title}</p>
      {items.map((li) => (
        <div key={li.id} className="flex justify-between gap-3 text-slate-300">
          <span>{li.component_name}</span>
          <span className={positive ? "text-emerald-400" : "text-red-300"}>{positive ? "" : "−"}{formatCurrency(li.amount)}</span>
        </div>
      ))}
    </div>
  );
}

function DownloadButton({ slip }: { slip: Payslip }) {
  const [busy, setBusy] = useState(false);
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        try {
          await payrollService.downloadPayslip(slip.id, `payslip_${slip.employee_code}_${slip.year}_${String(slip.month).padStart(2, "0")}.pdf`);
        } finally {
          setBusy(false);
        }
      }}
    >
      {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />} PDF
    </Button>
  );
}
