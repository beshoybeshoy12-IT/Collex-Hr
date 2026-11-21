"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Check, Plus, Scale, Star, Trash2, Users, Pencil, X } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { emptyTargets, TargetPicker, toTargets, type TargetSelection } from "@/components/common/target-picker";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select, Textarea } from "@/components/ui/form";
import { payrollService } from "@/services/payroll";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, num } from "@/lib/utils";
import type { LateTier, PayrollPolicy } from "@/types";

const NEW_POLICY: Partial<PayrollPolicy> = {
  name: "",
  description: "",
  is_active: true,
  is_default: false,
  rate_base: "BASIC",
  daily_rate_divisor: "30",
  hourly_rate_divisor: "240",
  overtime_multiplier: "1.35",
  rest_day_multiplier: "2",
  deduct_absences: true,
  absence_penalty_days: "1",
  late_penalty_mode: "TIERED",
  late_allowance_minutes: 120,
  late_penalty_days: "0.5",
  late_tiers: [
    { from_minutes: 15, days: 0.25 },
    { from_minutes: 30, days: 0.5 },
    { from_minutes: 60, days: 1 },
  ],
  late_forgiven_times: 0,
  apply_social_insurance: true,
  apply_income_tax: false,
};

/** لوائح الأجور: each employee group follows one policy. */
export function PoliciesTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Partial<PayrollPolicy> | null>(null);
  const [members, setMembers] = useState<PayrollPolicy | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["payroll-policies"], queryFn: payrollService.policies });
  const refresh = () => qc.invalidateQueries({ queryKey: ["payroll-policies"] });
  const remove = useMutation({ mutationFn: payrollService.deletePolicy, onSuccess: refresh, onError: (e) => setError(apiErrorMessage(e)) });
  const makeDefault = useMutation({
    mutationFn: (p: PayrollPolicy) => payrollService.savePolicy({ id: p.id, is_default: true, is_active: true }),
    onSuccess: refresh,
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={Scale}
        title={t("payrollPolicies")}
        description={t("payrollPoliciesHelp")}
        actions={<Button onClick={() => setEditing({ ...NEW_POLICY })}><Plus className="h-4 w-4" /> {t("addPolicy")}</Button>}
      />
      <FormError message={error} />
      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("noPolicies")} />
      ) : (
        <div className="grid gap-5 lg:grid-cols-2 2xl:grid-cols-3">
          {data.results.map((p) => (
            <PolicyCard
              key={p.id}
              policy={p}
              onEdit={() => setEditing(p)}
              onMembers={() => setMembers(p)}
              onDefault={() => makeDefault.mutate(p)}
              onDelete={() => window.confirm(t("confirmDeletePolicy")) && remove.mutate(p.id)}
            />
          ))}
        </div>
      )}
      {editing && <PolicyDialog value={editing} onClose={() => setEditing(null)} />}
      {members && <MembersDialog policy={members} onClose={() => setMembers(null)} />}
    </div>
  );
}

function PolicyCard({
  policy: p,
  onEdit,
  onMembers,
  onDefault,
  onDelete,
}: {
  policy: PayrollPolicy;
  onEdit: () => void;
  onMembers: () => void;
  onDefault: () => void;
  onDelete: () => void;
}) {
  const t = useTranslations("App");
  const lateSummary = {
    NONE: t("lateNone"),
    HALF_DAY_OVER_LIMIT: t("lateFixedSummary", { minutes: p.late_allowance_minutes, days: num(p.late_penalty_days) }),
    PER_MINUTE: t("latePerMinuteSummary", { minutes: p.late_allowance_minutes }),
    TIERED: t("lateTieredSummary", { tiers: p.late_tiers.length, forgiven: p.late_forgiven_times }),
  }[p.late_penalty_mode];

  return (
    <Card className={cn("flex flex-col", p.is_default && "ring-1 ring-violet-500/40", !p.is_active && "opacity-60")}>
      <CardContent className="flex flex-1 flex-col gap-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="truncate text-base font-semibold text-white">{p.name}</p>
              {p.is_default && <Badge><Star className="me-1 h-3 w-3" /> {t("defaultPolicy")}</Badge>}
              {!p.is_active && <Badge variant="neutral">{t("inactive")}</Badge>}
            </div>
            {p.description && <p className="mt-1 line-clamp-2 text-sm text-slate-400">{p.description}</p>}
          </div>
          <button
            type="button"
            onClick={onMembers}
            className="flex shrink-0 flex-col items-center rounded-xl border border-white/[0.06] bg-white/[0.03] px-3 py-2 hover:bg-white/[0.06]"
          >
            <span className="text-xl font-bold tabular-nums text-white">{p.employee_count}</span>
            <span className="text-[11px] text-slate-400">{t("employeesWord")}</span>
          </button>
        </div>

        <dl className="grid gap-2 text-sm">
          <Rule label={t("dayValue")} value={t("dayValueSummary", { base: t(p.rate_base === "TOTAL" ? "totalWageShort" : "basicWageShort"), divisor: num(p.daily_rate_divisor) })} />
          <Rule label={t("overtime")} value={t("overtimeSummary", { normal: num(p.overtime_multiplier), rest: num(p.rest_day_multiplier) })} />
          <Rule label={t("absence")} value={p.deduct_absences ? t("absenceSummary", { days: num(p.absence_penalty_days) }) : t("noDeduction")} />
          <Rule label={t("lateness")} value={lateSummary} />
        </dl>

        <div className="flex flex-wrap gap-2">
          <Flag on={p.apply_social_insurance} label={t("socialInsurance")} />
          <Flag on={p.apply_income_tax} label={t("incomeTax")} />
        </div>

        <div className="mt-auto flex flex-wrap items-center gap-1 border-t border-white/[0.06] pt-3">
          <Button variant="ghost" size="sm" onClick={onMembers}><Users className="h-4 w-4" /> {t("policyEmployees")}</Button>
          <Button variant="ghost" size="sm" onClick={onEdit}><Pencil className="h-4 w-4" /> {t("edit")}</Button>
          {!p.is_default && (
            <>
              <Button variant="ghost" size="sm" onClick={onDefault}><Star className="h-4 w-4" /> {t("makeDefault")}</Button>
              <Button variant="ghost" size="icon" className="ms-auto hover:bg-red-500/10 hover:text-red-400" aria-label={t("delete")} onClick={onDelete}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

function Rule({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 rounded-lg bg-white/[0.03] px-3 py-2">
      <dt className="shrink-0 text-slate-500">{label}</dt>
      <dd className="text-end text-slate-200">{value}</dd>
    </div>
  );
}

function Flag({ on, label }: { on: boolean; label: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs",
        on ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-300" : "border-white/[0.06] text-slate-500"
      )}
    >
      {on ? <Check className="h-3.5 w-3.5" /> : <X className="h-3.5 w-3.5" />} {label}
    </span>
  );
}

// ─── Editor ───────────────────────────────────────────────────────────────────

function Section({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <fieldset className="space-y-3 rounded-xl border border-white/[0.06] p-4">
      <legend className="px-1 text-sm font-semibold text-white">{title}</legend>
      {hint && <p className="-mt-1 text-xs leading-relaxed text-slate-500">{hint}</p>}
      {children}
    </fieldset>
  );
}

function PolicyDialog({ value, onClose }: { value: Partial<PayrollPolicy>; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState<Partial<PayrollPolicy>>(value);
  const [error, setError] = useState<string | null>(null);
  const set = <K extends keyof PayrollPolicy>(k: K, v: PayrollPolicy[K]) => setForm((f) => ({ ...f, [k]: v }));
  const tiers = form.late_tiers ?? [];
  const setTier = (i: number, patch: Partial<LateTier>) => set("late_tiers", tiers.map((tier, j) => (j === i ? { ...tier, ...patch } : tier)));

  const save = useMutation({
    mutationFn: () => {
      const body = { ...form };
      delete body.employee_count;
      return payrollService.savePolicy(body);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["payroll-policies"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  const numField = (k: keyof PayrollPolicy, label: string, hint?: string, step = "any") => (
    <Field label={label} hint={hint}>
      <Input type="number" step={step} min={0} required value={String(form[k] ?? "")} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
    </Field>
  );

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-3xl" title={form.id ? t("editPolicy") : t("addPolicy")} description={t("policyDialogHint")}>
        <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("name")}><Input required value={form.name ?? ""} onChange={(e) => set("name", e.target.value)} placeholder={t("policyNamePlaceholder")} /></Field>
            <div className="flex flex-wrap items-end gap-5 pb-2">
              <Checkbox label={t("active")} checked={form.is_active ?? true} disabled={form.is_default} onChange={(e) => set("is_active", e.target.checked)} />
              {!value.is_default && <Checkbox label={t("defaultPolicy")} checked={form.is_default ?? false} onChange={(e) => set("is_default", e.target.checked)} />}
            </div>
          </div>
          <Field label={t("description")}><Textarea rows={2} value={form.description ?? ""} onChange={(e) => set("description", e.target.value)} /></Field>

          <Section title={t("dayValue")} hint={t("dayValueHint")}>
            <div className="grid gap-4 sm:grid-cols-3">
              <Field label={t("rateBase")}>
                <Select value={form.rate_base} onChange={(e) => set("rate_base", e.target.value as PayrollPolicy["rate_base"])}>
                  <option value="BASIC">{t("basicWage")}</option>
                  <option value="TOTAL">{t("totalWage")}</option>
                </Select>
              </Field>
              {numField("daily_rate_divisor", t("dailyRateDivisor"))}
              {numField("hourly_rate_divisor", t("hourlyRateDivisor"))}
            </div>
          </Section>

          <Section title={t("overtime")} hint={t("overtimeHint")}>
            <div className="grid gap-4 sm:grid-cols-2">
              {numField("overtime_multiplier", t("overtimeNormal"))}
              {numField("rest_day_multiplier", t("overtimeRestDay"))}
            </div>
          </Section>

          <Section title={t("absence")}>
            <div className="grid items-end gap-4 sm:grid-cols-2">
              <Checkbox label={t("deductAbsences")} checked={form.deduct_absences ?? true} onChange={(e) => set("deduct_absences", e.target.checked)} />
              {form.deduct_absences && numField("absence_penalty_days", t("absencePenaltyDays"), t("absencePenaltyHint"))}
            </div>
          </Section>

          <Section title={t("lateness")}>
            <Field label={t("latePenaltyMode")}>
              <Select value={form.late_penalty_mode} onChange={(e) => set("late_penalty_mode", e.target.value as PayrollPolicy["late_penalty_mode"])}>
                <option value="TIERED">{t("lateTiered")}</option>
                <option value="HALF_DAY_OVER_LIMIT">{t("lateFixed")}</option>
                <option value="PER_MINUTE">{t("latePerMinute")}</option>
                <option value="NONE">{t("lateNone")}</option>
              </Select>
            </Field>
            {form.late_penalty_mode === "TIERED" && (
              <div className="space-y-3">
                <p className="text-xs leading-relaxed text-slate-500">{t("lateTiersHint")}</p>
                <div className="overflow-hidden rounded-lg border border-white/[0.06]">
                  <div className="grid grid-cols-[1fr_1fr_auto] gap-3 bg-white/[0.03] px-3 py-2 text-xs text-slate-400">
                    <span>{t("lateFromMinutes")}</span>
                    <span>{t("deductDays")}</span>
                    <span className="w-8" />
                  </div>
                  {tiers.map((tier, i) => (
                    <div key={i} className="grid grid-cols-[1fr_1fr_auto] items-center gap-3 border-t border-white/[0.04] px-3 py-2">
                      <Input type="number" min={1} required value={tier.from_minutes} onChange={(e) => setTier(i, { from_minutes: Number(e.target.value) })} />
                      <Input type="number" min={0} step="0.25" required value={tier.days} onChange={(e) => setTier(i, { days: Number(e.target.value) })} />
                      <Button type="button" variant="ghost" size="icon" className="hover:text-red-400" aria-label={t("delete")} onClick={() => set("late_tiers", tiers.filter((_, j) => j !== i))}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  ))}
                </div>
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => set("late_tiers", [...tiers, { from_minutes: (tiers.at(-1)?.from_minutes ?? 0) + 30, days: 1 }])}
                  >
                    <Plus className="h-3.5 w-3.5" /> {t("addTier")}
                  </Button>
                  <div className="w-full sm:w-64">{numField("late_forgiven_times", t("lateForgivenTimes"), undefined, "1")}</div>
                </div>
              </div>
            )}
            {(form.late_penalty_mode === "HALF_DAY_OVER_LIMIT" || form.late_penalty_mode === "PER_MINUTE") && (
              <div className="grid gap-4 sm:grid-cols-2">
                {numField("late_allowance_minutes", t("lateAllowance"), undefined, "1")}
                {form.late_penalty_mode === "HALF_DAY_OVER_LIMIT" && numField("late_penalty_days", t("latePenaltyDays"))}
              </div>
            )}
          </Section>

          <Section title={t("insuranceAndTax")} hint={t("insuranceAndTaxHint")}>
            <div className="flex flex-wrap gap-6">
              <Checkbox label={t("applyInsurance")} checked={form.apply_social_insurance ?? true} onChange={(e) => set("apply_social_insurance", e.target.checked)} />
              <Checkbox label={t("applyTax")} checked={form.apply_income_tax ?? false} onChange={(e) => set("apply_income_tax", e.target.checked)} />
            </div>
          </Section>

          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ─── Members ──────────────────────────────────────────────────────────────────

function MembersDialog({ policy, onClose }: { policy: PayrollPolicy; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [targets, setTargets] = useState<TargetSelection>(emptyTargets);
  const [error, setError] = useState<string | null>(null);
  const { data: members, isLoading } = useQuery({
    queryKey: ["payroll-policy-members", policy.id],
    queryFn: () => payrollService.policyMembers(policy.id),
  });
  const assign = useMutation({
    mutationFn: () => payrollService.assignPolicy(policy.id, toTargets(targets)),
    onSuccess: () => {
      setAdding(false);
      setTargets(emptyTargets());
      qc.invalidateQueries({ queryKey: ["payroll-policies"] });
      qc.invalidateQueries({ queryKey: ["payroll-policy-members"] });
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={t("policyEmployeesOf", { name: policy.name })} description={policy.is_default ? t("defaultPolicyMembersHint") : t("policyMembersHint")}>
        <div className="space-y-4">
          <FormError message={error} />
          {adding ? (
            <div className="space-y-3 rounded-xl border border-violet-500/20 bg-violet-500/[0.04] p-4">
              <TargetPicker value={targets} onChange={setTargets} />
              <p className="text-xs text-slate-500">{t("movePolicyHint")}</p>
              <div className="flex gap-2">
                <Button onClick={() => assign.mutate()} disabled={!targets.ids.size || assign.isPending}><Check className="h-4 w-4" /> {t("applyPolicy")}</Button>
                <Button variant="ghost" onClick={() => setAdding(false)}>{t("cancel")}</Button>
              </div>
            </div>
          ) : (
            <Button variant="outline" onClick={() => setAdding(true)}><Plus className="h-4 w-4" /> {t("addEmployeesToPolicy")}</Button>
          )}
          {isLoading ? (
            <LoadingRows rows={3} />
          ) : !members?.length ? (
            <EmptyState message={t("noPolicyMembers")} />
          ) : (
            <div className="max-h-80 divide-y divide-white/[0.04] overflow-y-auto rounded-xl border border-white/[0.06]">
              {members.map((m) => (
                <div key={m.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-white">{m.full_name}</p>
                    <p className="text-xs text-slate-500">{m.employee_code}{m.department_name ? ` · ${m.department_name}` : ""}</p>
                  </div>
                  {m.is_insured && <Badge variant="info">{t("insured")}</Badge>}
                </div>
              ))}
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
