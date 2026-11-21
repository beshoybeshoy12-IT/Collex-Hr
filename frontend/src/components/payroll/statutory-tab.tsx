"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { CheckCircle2, Landmark, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { LoadingRows, SectionHeader } from "@/components/common/page";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, FormError } from "@/components/ui/form";
import { payrollService } from "@/services/payroll";
import { apiErrorMessage } from "@/lib/api-error";
import { formatCurrency, num } from "@/lib/utils";
import type { PayrollStatutory } from "@/types";

/** التأمينات والضرائب: statutory figures, the same for every employee. */
export function StatutoryTab() {
  const { data } = useQuery({ queryKey: ["payroll-statutory"], queryFn: payrollService.getStatutory });
  return data ? <StatutoryForm initial={data} /> : <LoadingRows />;
}

type Bracket = { up_to: number | null; rate: number };

function StatutoryForm({ initial }: { initial: PayrollStatutory }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState(initial);
  const [brackets, setBrackets] = useState<Bracket[]>(initial.tax_brackets);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: () => payrollService.saveStatutory({ ...form, tax_brackets: brackets.map((b, i) => ({ ...b, up_to: i === brackets.length - 1 ? null : b.up_to })) }),
    onSuccess: (data) => {
      setSaved(true);
      setError(null);
      setBrackets(data.tax_brackets);
      qc.invalidateQueries({ queryKey: ["payroll-statutory"] });
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const field = (k: keyof PayrollStatutory, label: string, hint?: string) => (
    <Field label={label} hint={hint}>
      <Input type="number" step="any" min={0} required value={String(form[k] ?? "")} onChange={(e) => { setSaved(false); setForm({ ...form, [k]: e.target.value }); }} />
    </Field>
  );
  const setRow = (i: number, patch: Partial<Bracket>) => { setSaved(false); setBrackets(brackets.map((b, j) => (j === i ? { ...b, ...patch } : b))); };
  const lower = (i: number) => (i === 0 ? 0 : brackets[i - 1].up_to ?? 0);

  return (
    <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <SectionHeader
        icon={Landmark}
        title={t("insuranceAndTax")}
        description={t("statutoryHelp")}
        actions={
          <>
            {saved && <span className="flex items-center gap-1 text-sm text-emerald-400"><CheckCircle2 className="h-4 w-4" /> {t("saved")}</span>}
            <Button type="submit" disabled={save.isPending}>{t("save")}</Button>
          </>
        }
      />
      <FormError message={error} />
      <div className="grid gap-5 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><ShieldCheck className="h-5 w-5 text-sky-400" /> {t("socialInsurance")}</CardTitle>
            <p className="text-sm text-slate-400">{t("insuranceLawHint")}</p>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              {field("insurance_employee_rate", t("employeeRate"))}
              {field("insurance_employer_rate", t("employerRate"))}
              {field("insurance_min_wage", t("minInsurable"))}
              {field("insurance_max_wage", t("maxInsurable"))}
            </div>
            <div className="rounded-lg bg-white/[0.03] p-3 text-xs">
              <p className="mb-2 text-slate-500">{t("insuranceExampleTitle")} <bdi className="text-slate-300">{formatCurrency(form.insurance_max_wage)}</bdi></p>
              <div className="grid grid-cols-2 gap-2">
                <div className="flex justify-between gap-2"><span className="text-slate-400">{t("employeeShare")}</span><bdi className="text-slate-200">{formatCurrency((num(form.insurance_max_wage) * num(form.insurance_employee_rate)) / 100)}</bdi></div>
                <div className="flex justify-between gap-2"><span className="text-slate-400">{t("employerShare")}</span><bdi className="text-slate-200">{formatCurrency((num(form.insurance_max_wage) * num(form.insurance_employer_rate)) / 100)}</bdi></div>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><Landmark className="h-5 w-5 text-amber-400" /> {t("incomeTax")}</CardTitle>
            <p className="text-sm text-slate-400">{t("taxLawHint")}</p>
          </CardHeader>
          <CardContent className="space-y-4">
            {field("personal_exemption_annual", t("personalExemption"))}
            <div className="overflow-hidden rounded-lg border border-white/[0.06]">
              <div className="grid grid-cols-[1fr_1fr_6rem_auto] gap-3 bg-white/[0.03] px-3 py-2 text-xs text-slate-400">
                <span>{t("bracketFrom")}</span>
                <span>{t("bracketTo")}</span>
                <span>{t("rate")}</span>
                <span className="w-8" />
              </div>
              {brackets.map((b, i) => {
                const last = i === brackets.length - 1;
                return (
                  <div key={i} className="grid grid-cols-[1fr_1fr_6rem_auto] items-center gap-3 border-t border-white/[0.04] px-3 py-2">
                    <span className="text-sm tabular-nums text-slate-400">{formatCurrency(lower(i))}</span>
                    {last ? (
                      <span className="text-sm text-slate-400">{t("andAbove")}</span>
                    ) : (
                      <Input type="number" min={0} required value={b.up_to ?? ""} onChange={(e) => setRow(i, { up_to: Number(e.target.value) })} />
                    )}
                    <Input type="number" min={0} max={100} step="any" required value={b.rate} onChange={(e) => setRow(i, { rate: Number(e.target.value) })} />
                    <Button type="button" variant="ghost" size="icon" className="hover:text-red-400" disabled={brackets.length <= 1} aria-label={t("delete")}
                      onClick={() => { setSaved(false); setBrackets(brackets.filter((_, j) => j !== i)); }}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                );
              })}
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                setSaved(false);
                const prev = brackets.length > 1 ? brackets[brackets.length - 2].up_to ?? 0 : 0;
                const copy = [...brackets];
                copy.splice(copy.length - 1, 0, { up_to: prev + 100000, rate: brackets.at(-1)?.rate ?? 0 });
                setBrackets(copy);
              }}
            >
              <Plus className="h-3.5 w-3.5" /> {t("addBracket")}
            </Button>
          </CardContent>
        </Card>
      </div>
      <p className="text-xs text-amber-400">{t("statutoryWarning")}</p>
    </form>
  );
}
