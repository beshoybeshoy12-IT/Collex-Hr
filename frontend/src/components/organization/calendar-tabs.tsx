"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { CalendarDays, ChevronLeft, ChevronRight, Clock, Moon, Pencil, Plus, Trash2, Users } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { EmployeeChecklist, UnitChecklist } from "@/components/common/target-picker";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, formatDate, formatTime } from "@/lib/utils";
import type { Holiday, Shift } from "@/types";
import { TimeInput } from "@/components/ui/time-input";

// Python weekday numbers (Mon=0 … Sun=6)
const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6];

/** Who works a shift as their regular shift, chosen while adding or editing it. */
type ApplyTo = "keep" | "company" | "departments" | "employees";
const APPLY_TO: ApplyTo[] = ["keep", "company", "departments", "employees"];

export function HolidaysTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [year, setYear] = useState(new Date().getFullYear());
  const [form, setForm] = useState<Partial<Holiday> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["holidays", year], queryFn: () => orgService.holidays(year) });
  const save = useMutation({
    mutationFn: () => orgService.saveHoliday({ ...form, end_date: form?.end_date || null }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["holidays"] });
      setForm(null);
      setError(null);
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const remove = useMutation({ mutationFn: orgService.deleteHoliday, onSuccess: () => qc.invalidateQueries({ queryKey: ["holidays"] }) });

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={CalendarDays}
        title={t("holidays")}
        description={t("holidaysHelp")}
        actions={
          <>
            <div className="flex items-center rounded-lg border border-white/10 bg-white/[0.03]">
              <Button variant="ghost" size="icon" onClick={() => setYear(year - 1)} aria-label="previous year"><ChevronRight className="h-4 w-4 ltr:rotate-180" /></Button>
              <span className="min-w-14 text-center font-semibold tabular-nums text-white">{year}</span>
              <Button variant="ghost" size="icon" onClick={() => setYear(year + 1)} aria-label="next year"><ChevronLeft className="h-4 w-4 ltr:rotate-180" /></Button>
            </div>
            <Button onClick={() => setForm({ is_paid: true })}><Plus className="h-4 w-4" /> {t("addHoliday")}</Button>
          </>
        }
      />
      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("noHolidays")} />
      ) : (
        <div className="divide-y divide-white/[0.04] overflow-hidden rounded-2xl border border-white/[0.06] bg-slate-900/40">
          {data.results.map((h) => (
            <div key={h.id} className="flex items-center justify-between px-4 py-3">
              <div>
                <p className="font-medium text-white">{h.name}</p>
                <p className="text-xs text-slate-400">{formatDate(h.date)}{h.end_date && h.end_date !== h.date ? ` → ${formatDate(h.end_date)}` : ""}</p>
              </div>
              <div className="flex items-center gap-2">
                {!h.is_paid && <Badge variant="warning">{t("unpaid")}</Badge>}
                <Button variant="ghost" size="icon" onClick={() => setForm(h)} aria-label={t("edit")}><Pencil className="h-4 w-4" /></Button>
                <Button variant="ghost" size="icon" className="hover:text-red-400" aria-label={t("delete")} onClick={() => window.confirm(t("confirmDelete")) && remove.mutate(h.id)}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
      {form && (
        <Dialog open onOpenChange={(o) => !o && setForm(null)}>
          <DialogContent title={form.id ? t("editHoliday") : t("addHoliday")}>
            <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
              <FormError message={error} />
              <Field label={t("name")}><Input required value={form.name ?? ""} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <div className="grid grid-cols-2 gap-4">
                <Field label={t("from")}><DateInput required value={form.date ?? ""} onChange={(v) => setForm({ ...form, date: v })} /></Field>
                <Field label={t("toOptional")}><DateInput value={form.end_date ?? ""} onChange={(v) => setForm({ ...form, end_date: v })} /></Field>
              </div>
              <Checkbox label={t("paidHoliday")} checked={form.is_paid ?? true} onChange={(e) => setForm({ ...form, is_paid: e.target.checked })} />
              <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
            </form>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}

export function ShiftsTab() {
  const t = useTranslations("App");
  const locale = useLocale();
  const tDay = useTranslations("Weekday");
  const qc = useQueryClient();
  const [form, setForm] = useState<Partial<Shift> | null>(null);
  const [applyTo, setApplyTo] = useState<ApplyTo>("keep");
  const [units, setUnits] = useState<Set<string>>(new Set());
  const [people, setPeople] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["shifts"], queryFn: orgService.shifts });
  const open = (next: Partial<Shift>) => {
    setForm(next);
    setApplyTo("keep");
    setUnits(new Set());
    setPeople(new Set());
    setError(null);
  };
  const save = useMutation({
    mutationFn: () =>
      orgService.saveShift({
        ...form!,
        apply_to: applyTo,
        apply_departments: applyTo === "departments" ? [...units] : [],
        apply_employees: applyTo === "employees" ? [...people] : [],
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["shifts"] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      setForm(null);
      setError(null);
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const applyMissing = (applyTo === "departments" && !units.size) || (applyTo === "employees" && !people.size);
  const weekend = form?.weekend_days ?? [];

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={Clock}
        title={t("shifts")}
        description={t("shiftsHelp")}
        actions={
          <Button onClick={() => open({ grace_period_minutes: 15, early_exit_grace_minutes: 15, weekend_days: [4, 5] })}>
            <Plus className="h-4 w-4" /> {t("addShift")}
          </Button>
        }
      />
      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("noShifts")} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data.results.map((s) => (
            <Card key={s.id}>
              <CardContent className="space-y-3 p-5">
                <div className="flex items-start justify-between">
                  <p className="flex items-center gap-2 font-medium text-white">{s.crosses_midnight && <Moon className="h-4 w-4 text-indigo-400" />}{s.name}</p>
                  <Button variant="ghost" size="icon" onClick={() => open(s)} aria-label={t("edit")}><Pencil className="h-4 w-4" /></Button>
                </div>
                <p className="text-2xl font-semibold tabular-nums text-white">
                  <bdi>{formatTime(s.start_time)} – {formatTime(s.end_time)}</bdi>
                </p>
                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="rounded-full bg-white/[0.05] px-2.5 py-1 text-slate-300">{t("hoursValue", { hours: s.duration_hours })}</span>
                  <span className="rounded-full bg-white/[0.05] px-2.5 py-1 text-slate-300">{t("grace")} {s.grace_period_minutes} {t("minutes")}</span>
                </div>
                <p className="flex items-center gap-1.5 text-xs text-slate-400">
                  <Users className="h-3.5 w-3.5" /> {t("shiftEmployeeCount", { count: s.employee_count ?? 0 })}
                </p>
                <p className="text-xs text-slate-500">
                  {t("weekend")}: {s.weekend_days.length ? new Intl.ListFormat(locale).format(s.weekend_days.map((d) => tDay(String(d)))) : t("companyDefault")}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {form && (
        <Dialog open onOpenChange={(o) => !o && setForm(null)}>
          <DialogContent title={form.id ? t("editShift") : t("addShift")} description={t("nightShiftHint")}>
            <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
              <FormError message={error} />
              <div className="space-y-2 rounded-lg border border-violet-500/20 bg-violet-500/[0.06] p-3">
                <p className="text-sm font-medium text-white">{t("applyShiftTo")}</p>
                <div className="grid grid-cols-2 gap-1 rounded-lg border border-white/10 bg-white/[0.03] p-0.5 text-sm sm:grid-cols-4">
                  {APPLY_TO.map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setApplyTo(m)}
                      className={cn("rounded-md px-2 py-1.5 transition-colors", applyTo === m ? "on-accent bg-violet-600 text-white" : "text-slate-400 hover:text-slate-200")}
                    >
                      {t(m === "keep" ? (form.id ? "apply_keep" : "apply_later") : `apply_${m}`)}
                    </button>
                  ))}
                </div>
                <p className="text-xs leading-relaxed text-slate-400">
                  {applyTo === "keep" ? t(form.id ? "applyKeepHint" : "applyLaterHint") : t(`apply_${applyTo}_hint`)}
                </p>
                {applyTo === "departments" && <UnitChecklist value={units} onChange={setUnits} />}
                {applyTo === "employees" && <EmployeeChecklist value={people} onChange={setPeople} />}
              </div>
              <Field label={t("name")}><Input required value={form.name ?? ""} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <div className="grid grid-cols-2 gap-4">
                <Field label={t("start")}><TimeInput required value={form.start_time?.slice(0, 5) ?? ""} onChange={(v) => setForm({ ...form, start_time: v })} /></Field>
                <Field label={t("end")}><TimeInput required value={form.end_time?.slice(0, 5) ?? ""} onChange={(v) => setForm({ ...form, end_time: v })} /></Field>
                <Field label={t("lateGrace")}><Input type="number" min={0} value={form.grace_period_minutes ?? 15} onChange={(e) => setForm({ ...form, grace_period_minutes: Number(e.target.value) })} /></Field>
                <Field label={t("earlyGrace")}><Input type="number" min={0} value={form.early_exit_grace_minutes ?? 15} onChange={(e) => setForm({ ...form, early_exit_grace_minutes: Number(e.target.value) })} /></Field>
              </div>
              <Field label={t("weekend")}>
                <div className="flex flex-wrap gap-3">
                  {WEEKDAYS.map((d) => (
                    <Checkbox
                      key={d}
                      label={tDay(String(d))}
                      checked={weekend.includes(d)}
                      onChange={(e) => setForm({ ...form, weekend_days: e.target.checked ? [...weekend, d] : weekend.filter((x) => x !== d) })}
                    />
                  ))}
                </div>
              </Field>
              <Button type="submit" className="w-full" disabled={save.isPending || applyMissing}>{t("save")}</Button>
            </form>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
