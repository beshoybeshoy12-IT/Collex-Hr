"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { CheckCircle2, ChevronLeft, ChevronRight, Clock3, TrendingUp } from "lucide-react";
import { SectionHeader } from "@/components/common/page";
import { Checkbox, Field, FormError } from "@/components/ui/form";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { treeOrder } from "./structure-tab";
import { CompanyCard } from "./company-card";
import { employeeService } from "@/services/employees";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { orgService, type SystemSettings } from "@/services/org";
import type { Department } from "@/types";
import { apiErrorMessage } from "@/lib/api-error";
import { cn } from "@/lib/utils";

const FORMATS: { value: SystemSettings["time_format"]; label: string; sample: string }[] = [
  { value: "24h", label: "time24h", sample: "time24hSample" },
  { value: "12h", label: "time12h", sample: "time12hSample" },
];

/** Company-wide settings: the organization's names and logo, the time format, and when late requests go up. */
export function GeneralTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["system-settings"], queryFn: orgService.systemSettings });
  const save = useMutation({
    mutationFn: (patch: Partial<SystemSettings>) => orgService.updateSystemSettings(patch),
    onSuccess: (next) => qc.setQueryData(["system-settings"], next),
  });
  const current = data?.time_format;
  const { data: units } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const [editing, setEditing] = useState(false);
  const rtl = useLocale() === "ar";
  const total = units?.results.length ?? 0;

  return (
    <div className="space-y-5">
      <CompanyCard settings={data} />
      <SectionHeader icon={Clock3} title={t("timeFormat")} description={t("timeFormatHelp")} />
      <FormError message={save.isError ? apiErrorMessage(save.error) : null} />
      <div className="grid max-w-2xl gap-4 sm:grid-cols-2">
        {FORMATS.map((f) => {
          const active = current === f.value;
          return (
            <button
              key={f.value}
              type="button"
              disabled={!data || save.isPending}
              aria-pressed={active}
              onClick={() => !active && save.mutate({ time_format: f.value })}
              className={cn(
                "flex flex-col items-start gap-2 rounded-2xl border p-5 text-start transition-colors disabled:opacity-60",
                active ? "border-violet-500/60 bg-violet-500/10" : "border-white/10 bg-white/[0.03] hover:border-white/20"
              )}
            >
              <span className="flex w-full items-center justify-between gap-2">
                <span className="font-semibold text-white">{t(f.label)}</span>
                {active && <CheckCircle2 className="h-5 w-5 text-violet-400" />}
              </span>
              <bdi className="text-2xl font-bold tabular-nums text-slate-200">{t(f.sample)}</bdi>
            </button>
          );
        })}
      </div>

      {/* the card is the button that opens the settings */}
      <button
        type="button"
        disabled={!data}
        onClick={() => setEditing(true)}
        title={t("clickToEdit")}
        className="surface-lift group flex w-full items-center gap-4 rounded-2xl border border-white/[0.07] bg-slate-900 p-5 text-start transition-colors hover:border-violet-500/40 disabled:opacity-60"
      >
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-violet-500/15 text-violet-400">
          <TrendingUp className="h-5 w-5" />
        </span>
        <span className="min-w-0 flex-1 space-y-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-white">{t("escalation")}</span>
            <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold",
              data?.approval_escalation_enabled ? "bg-emerald-500/15 text-emerald-400" : "bg-white/[0.06] text-slate-400")}>
              {data?.approval_escalation_enabled ? t("escalationOnLabel") : t("escalationOffLabel")}
            </span>
          </span>
          <span className="block text-sm text-slate-400">
            {data?.approval_escalation_enabled
              ? t("escalationSummary", { h: data.approval_escalation_hours, n: data.escalation_unit_ids.length, total })
              : t("escalationOffSummary")}
          </span>
        </span>
        {rtl ? <ChevronLeft className="h-5 w-5 text-slate-500 group-hover:text-slate-300" /> : <ChevronRight className="h-5 w-5 text-slate-500 group-hover:text-slate-300" />}
      </button>

      {editing && data && (
        <EscalationDialog settings={data} units={units?.results ?? []} onClose={() => setEditing(false)}
          onSaved={(next) => qc.setQueryData(["system-settings"], next)} />
      )}
    </div>
  );
}

/** Escalation of late requests: on / off, after how many hours, and for which units. */
function EscalationDialog({ settings, units, onClose, onSaved }: {
  settings: SystemSettings;
  units: Department[];
  onClose: () => void;
  onSaved: (next: SystemSettings) => void;
}) {
  const t = useTranslations("App");
  const tStructure = useTranslations("Structure");
  const [enabled, setEnabled] = useState(settings.approval_escalation_enabled);
  const [hours, setHours] = useState(String(settings.approval_escalation_hours));
  const [chosen, setChosen] = useState<Set<string>>(() => new Set(settings.escalation_unit_ids));
  const rows = useMemo(() => treeOrder(units), [units]);
  const save = useMutation({
    mutationFn: () => orgService.updateSystemSettings({
      approval_escalation_enabled: enabled,
      approval_escalation_hours: Number(hours),
      escalation_unit_ids: [...chosen],
    }),
    onSuccess: (next) => { onSaved(next); onClose(); },
  });
  const toggle = (id: string) => setChosen((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const h = Number(hours);

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("escalation")} description={t("escalationHelp")} className="max-w-xl">
        <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={save.isError ? apiErrorMessage(save.error) : null} />
          <div className={cn("rounded-xl border p-4", enabled ? "border-emerald-500/30 bg-emerald-500/[0.06]" : "border-white/[0.08]")}>
            <Checkbox label={t("escalationEnable")} checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
          </div>

          <fieldset disabled={!enabled} className="space-y-5 disabled:opacity-50">
            <Field label={t("escalationHoursLabel")} className="w-56">
              <Input type="number" min={1} max={720} required={enabled} dir="ltr" value={hours} onChange={(e) => setHours(e.target.value)} />
            </Field>
            {h > 0 && (
              <p className="rounded-lg border border-white/[0.06] bg-white/[0.03] p-3 text-sm leading-relaxed text-slate-400">
                {t("escalationExample", { h, h2: h * 2 })}
              </p>
            )}

            <div className="space-y-2">
              <div className="flex items-center justify-between gap-3">
                <span className="text-sm font-medium text-slate-300">{t("escalationUnits")}</span>
                {rows.length > 0 && (
                  <span className="flex gap-3 text-xs">
                    <button type="button" className="text-violet-400 hover:underline" onClick={() => setChosen(new Set(units.map((u) => u.id)))}>{t("selectAll")}</button>
                    <button type="button" className="text-slate-400 hover:underline" onClick={() => setChosen(new Set())}>{t("selectNone")}</button>
                  </span>
                )}
              </div>
              {rows.length === 0 ? (
                <p className="text-sm text-slate-500">{t("noUnitsForEscalation")}</p>
              ) : (
                <div className="max-h-64 space-y-1 overflow-y-auto rounded-xl border border-white/[0.06] p-2">
                  {rows.map(({ unit, depth }) => (
                    <label key={unit.id} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-sm text-slate-300 hover:bg-white/[0.04]"
                      style={{ paddingInlineStart: `${0.5 + depth * 1.25}rem` }}>
                      <input type="checkbox" className="h-4 w-4 accent-violet-600" checked={chosen.has(unit.id)} onChange={() => toggle(unit.id)} />
                      <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] text-slate-400">{tStructure(`kind_${unit.kind}`)}</span>
                      <span className="truncate">{unit.name}</span>
                    </label>
                  ))}
                </div>
              )}
              <p className="text-xs text-slate-500">{t("escalationUnitsHint")}</p>
            </div>
          </fieldset>

          <div className="flex gap-2">
            <Button type="submit" className="flex-1" disabled={save.isPending}>{t("save")}</Button>
            <Button type="button" variant="ghost" onClick={onClose}>{t("cancel")}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
