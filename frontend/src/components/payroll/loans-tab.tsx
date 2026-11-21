"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Ban, HandCoins, Plus } from "lucide-react";
import { SectionHeader } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, FormError, Select, Textarea } from "@/components/ui/form";
import { payrollService } from "@/services/payroll";
import { employeeService } from "@/services/employees";
import { apiErrorMessage } from "@/lib/api-error";
import { formatCurrency, monthName, num } from "@/lib/utils";
import type { Loan } from "@/types";

const STATUS_VARIANT = { ACTIVE: "info", PAID: "success", CANCELLED: "neutral" } as const;

/** السلف: salary advances repaid by monthly installments deducted from the payroll. */
export function LoansTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [status, setStatus] = useState("ACTIVE");
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const { data, isLoading } = useQuery({
    queryKey: ["loans", status, page],
    queryFn: () => payrollService.loans({ status: status || undefined, page, page_size: 20 }),
  });
  const cancel = useMutation({ mutationFn: payrollService.cancelLoan, onSuccess: () => qc.invalidateQueries({ queryKey: ["loans"] }) });

  const columns: Column<Loan>[] = [
    { key: "employee", header: t("employee"), render: (l) => <span className="font-medium text-white">{l.employee_name}</span> },
    { key: "amount", header: t("amount"), render: (l) => formatCurrency(l.amount) },
    {
      key: "plan",
      header: t("installments"),
      render: (l) => (
        <span className="text-slate-300">
          {l.installments_count} × {formatCurrency(num(l.amount) / l.installments_count)}
          <span className="block text-xs text-slate-500">{t("startsIn", { month: `${monthName(l.start_month)} ${l.start_year}` })}</span>
        </span>
      ),
    },
    {
      key: "progress",
      header: t("repaid"),
      render: (l) => {
        const pct = num(l.amount) ? Math.round((num(l.paid_amount) / num(l.amount)) * 100) : 0;
        return (
          <div className="min-w-36 space-y-1">
            <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
              <div className="h-full rounded-full bg-emerald-500" style={{ width: `${pct}%` }} />
            </div>
            <p className="text-xs text-slate-400">{t("remainingAmount", { amount: formatCurrency(l.remaining_amount) })}</p>
          </div>
        );
      },
    },
    { key: "source", header: t("source"), render: (l) => <span className="text-xs text-slate-400">{l.request ? t("fromRequest") : t("addedByHr")}</span> },
    { key: "status", header: t("status"), render: (l) => <Badge variant={STATUS_VARIANT[l.status]}>{t(`loan_${l.status}`)}</Badge> },
    {
      key: "actions",
      header: "",
      render: (l) =>
        l.status === "ACTIVE" && (
          <Button size="sm" variant="outline" className="hover:text-red-400" onClick={() => window.confirm(t("confirmCancelLoan")) && cancel.mutate(l.id)}>
            <Ban className="h-3.5 w-3.5" /> {t("cancel")}
          </Button>
        ),
    },
  ];

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={HandCoins}
        title={t("loans")}
        description={t("loansHelp")}
        actions={
          <>
            <Select className="w-40" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
              <option value="ACTIVE">{t("loan_ACTIVE")}</option>
              <option value="PAID">{t("loan_PAID")}</option>
              <option value="CANCELLED">{t("loan_CANCELLED")}</option>
              <option value="">{t("all")}</option>
            </Select>
            <Button onClick={() => setAdding(true)}><Plus className="h-4 w-4" /> {t("addLoan")}</Button>
          </>
        }
      />
      <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={20} onPageChange={setPage} isLoading={isLoading} emptyMessage={t("noLoans")} />
      {adding && <LoanDialog onClose={() => setAdding(false)} />}
    </div>
  );
}

function LoanDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const now = new Date();
  const next = new Date(now.getFullYear(), now.getMonth() + 1, 1);
  const [form, setForm] = useState({
    employee: "",
    amount: "",
    installments_count: 3,
    start: `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, "0")}`,
    notes: "",
  });
  const [error, setError] = useState<string | null>(null);
  const { data: employees } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });
  const save = useMutation({
    mutationFn: () => {
      const [y, m] = form.start.split("-").map(Number);
      return payrollService.createLoan({
        employee: form.employee, amount: form.amount, installments_count: form.installments_count,
        start_year: y, start_month: m, notes: form.notes,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["loans"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const each = num(form.amount) / Math.max(form.installments_count, 1);

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("addLoan")} description={t("loanDialogHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("employee")}>
            <Select required value={form.employee} onChange={(e) => setForm({ ...form, employee: e.target.value })}>
              <option value="">—</option>
              {employees?.results.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_code})</option>)}
            </Select>
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("amount")}><Input type="number" min={1} step="any" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
            <Field label={t("installmentsCount")}><Input type="number" min={1} max={60} required value={form.installments_count} onChange={(e) => setForm({ ...form, installments_count: Number(e.target.value) })} /></Field>
            <Field label={t("firstInstallment")}><Input type="month" required value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} /></Field>
            <div className="flex items-end pb-2 text-sm text-slate-300">{each > 0 && t("monthlyInstallment", { amount: formatCurrency(each) })}</div>
          </div>
          <Field label={t("note")}><Textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
