"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ArrowRight, CalendarClock, Trash2, UserPlus } from "lucide-react";
import { SectionHeader } from "@/components/common/page";
import { emptyTargets, TargetPicker, toTargets, type TargetSelection } from "@/components/common/target-picker";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, FormError, Select } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, formatDate, formatTime } from "@/lib/utils";
import type { Shift, ShiftAssignment } from "@/types";

const PAGE_SIZE = 20;
const todayIso = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in local time

function periodState(a: ShiftAssignment, today: string) {
  if (a.start_date > today) return "upcoming";
  if (a.end_date && a.end_date < today) return "ended";
  return "current";
}

const STATE_VARIANT = { current: "success", upcoming: "info", ended: "neutral" } as const;

/** Per-date shift overrides for chosen employees (rotations, Ramadan hours, temporary night duty …). */
export function ShiftSchedule() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data: shiftList } = useQuery({ queryKey: ["shifts"], queryFn: orgService.shifts });
  const shifts = shiftList?.results ?? [];
  const [onlyCurrent, setOnlyCurrent] = useState(true);
  const [page, setPage] = useState(1);
  const [assigning, setAssigning] = useState(false);
  const today = todayIso();

  const { data, isLoading } = useQuery({
    queryKey: ["shift-assignments", onlyCurrent, page],
    queryFn: () =>
      orgService.shiftAssignments({ page, page_size: PAGE_SIZE, ordering: "start_date", ...(onlyCurrent ? { ends_after: today } : {}) }),
  });
  const remove = useMutation({
    mutationFn: orgService.deleteShiftAssignment,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["shift-assignments"] }),
  });

  const columns: Column<ShiftAssignment>[] = [
    {
      key: "employee",
      header: t("employee"),
      render: (a) => (
        <div>
          <p className="font-medium text-white">{a.employee_name}</p>
          <p className="text-xs text-slate-500">{a.employee_code}{a.department_name ? ` · ${a.department_name}` : ""}</p>
        </div>
      ),
    },
    {
      key: "shift",
      header: t("shift"),
      render: (a) => (
        <div>
          <p className="text-slate-200">{a.shift_name}</p>
          <p className="text-xs tabular-nums text-slate-500">
            <bdi>{formatTime(a.shift_start)} – {formatTime(a.shift_end)}</bdi>
          </p>
        </div>
      ),
    },
    {
      key: "period",
      header: t("period"),
      render: (a) => (
        <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-slate-300">
          {formatDate(a.start_date)}
          <ArrowRight className="h-3.5 w-3.5 text-slate-500 rtl:rotate-180" />
          {a.end_date ? formatDate(a.end_date) : <span className="text-slate-500">{t("openEnded")}</span>}
        </span>
      ),
    },
    {
      key: "state",
      header: t("status"),
      render: (a) => {
        const state = periodState(a, today);
        return <Badge variant={STATE_VARIANT[state]}>{t(`schedule_${state}`)}</Badge>;
      },
    },
    { key: "note", header: t("note"), render: (a) => <span className="text-slate-400">{a.note || "—"}</span> },
    {
      key: "actions",
      header: "",
      className: "w-12",
      render: (a) => (
        <Button
          variant="ghost"
          size="icon"
          className="hover:bg-red-500/10 hover:text-red-400"
          aria-label={t("delete")}
          onClick={() => window.confirm(t("confirmDelete")) && remove.mutate(a.id)}
        >
          <Trash2 className="h-4 w-4" />
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <SectionHeader
        icon={CalendarClock}
        title={t("shiftSchedule")}
        description={t("shiftScheduleHelp")}
        actions={
          <>
            <div className="flex rounded-lg border border-white/10 bg-white/[0.03] p-0.5 text-sm">
              {[true, false].map((v) => (
                <button
                  key={String(v)}
                  type="button"
                  onClick={() => { setOnlyCurrent(v); setPage(1); }}
                  className={cn(
                    "rounded-md px-3 py-1.5 transition-colors",
                    onlyCurrent === v ? "bg-white/10 text-white" : "text-slate-400 hover:text-slate-200"
                  )}
                >
                  {v ? t("currentAndUpcoming") : t("all")}
                </button>
              ))}
            </div>
            <Button onClick={() => setAssigning(true)} disabled={!shifts.length}>
              <UserPlus className="h-4 w-4" /> {t("assignShift")}
            </Button>
          </>
        }
      />
      <PagedTable
        columns={columns}
        rows={data?.results ?? []}
        count={data?.count ?? 0}
        page={page}
        pageSize={PAGE_SIZE}
        onPageChange={setPage}
        isLoading={isLoading}
        emptyMessage={t("noShiftAssignments")}
      />
      {assigning && <AssignShiftDialog shifts={shifts} onClose={() => setAssigning(false)} />}
    </div>
  );
}

function AssignShiftDialog({ shifts, onClose }: { shifts: Shift[]; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [targets, setTargets] = useState<TargetSelection>(emptyTargets);
  const [form, setForm] = useState({ shift: shifts[0]?.id ?? "", start_date: todayIso(), end_date: "", note: "" });
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      orgService.assignShift({
        ...toTargets(targets),
        shift: form.shift,
        start_date: form.start_date,
        end_date: form.end_date || null,
        note: form.note,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["shift-assignments"] });
      qc.invalidateQueries({ queryKey: ["attendance"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("assignShift")} description={t("assignShiftHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("shift")}>
            <Select required value={form.shift} onChange={(e) => setForm({ ...form, shift: e.target.value })}>
              {shifts.map((s) => (
                <option key={s.id} value={s.id}>{s.name} ({formatTime(s.start_time)} – {formatTime(s.end_time)})</option>
              ))}
            </Select>
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("from")}><DateInput required value={form.start_date} onChange={(v) => setForm({ ...form, start_date: v })} /></Field>
            <Field label={t("toOptional")} hint={t("openEndedHint")}>
              <DateInput min={form.start_date} value={form.end_date} onChange={(v) => setForm({ ...form, end_date: v })} />
            </Field>
          </div>

          <TargetPicker value={targets} onChange={setTargets} />

          <Field label={t("note")}><Input value={form.note} placeholder={t("shiftNotePlaceholder")} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
          <p className="rounded-lg border border-sky-500/20 bg-sky-500/10 p-3 text-xs leading-relaxed text-sky-200">{t("recalculateNotice")}</p>
          <Button type="submit" className="w-full" disabled={save.isPending || !targets.ids.size || !form.shift}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
