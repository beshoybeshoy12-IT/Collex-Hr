"use client";

/**
 * Administrative actions on an employee: referral to investigation, precautionary
 * suspension, penalties, rewards and end of service (see apps/employees/actions.py).
 */

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { Ban, CheckCircle2, FileSignature, Gavel, Pencil, PlayCircle } from "lucide-react";
import { StatusBadge } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { EmployeeSelect } from "@/components/common/employee-select";
import { PdfButton } from "@/components/common/download-buttons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Checkbox, Field, FormError, Select, Textarea } from "@/components/ui/form";
import { actionService, type ActionFilters, type ActionPayload } from "@/services/actions";
import { employeeService } from "@/services/employees";
import { orgService } from "@/services/org";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { formatCurrency, formatDate, formatTime } from "@/lib/utils";
import type { ActionType, EmployeeAction } from "@/types";
import { TitleOptions } from "@/components/organization/structure-tab";
import { DateTimeInput } from "@/components/ui/time-input";

export const ACTION_GROUPS: { key: string; types: ActionType[] }[] = [
  { key: "groupInvestigation", types: ["INVESTIGATION", "PRECAUTIONARY_SUSPENSION"] },
  {
    key: "groupPenalties",
    types: ["NOTICE", "WARNING", "DEDUCTION", "SUSPENSION", "RAISE_POSTPONEMENT", "PROMOTION_POSTPONEMENT", "DEMOTION"],
  },
  { key: "groupOther", types: ["REWARD", "PROMOTION", "TRANSFER", "TERMINATION"] },
];
/** the job (title / department / basic salary) changes from a date; cancelling puts it back */
export const JOB_CHANGES: ActionType[] = ["PROMOTION", "TRANSFER", "DEMOTION"];
export const ACTION_TYPES: ActionType[] = ACTION_GROUPS.flatMap((g) => g.types);
const PENALTIES: ActionType[] = [...ACTION_GROUPS[1].types, "TERMINATION"];
const SUSPENSIONS: ActionType[] = ["PRECAUTIONARY_SUSPENSION", "SUSPENSION"];
const REASONS = ["RESIGNATION", "END_OF_CONTRACT", "DISMISSAL", "MUTUAL", "RETIREMENT", "DEATH", "OTHER"];

type Form = Record<string, string | boolean>;

function today() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function addDays(iso: string, n: number) {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + n);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const month = (iso?: string | null) => (iso ? `${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "—");

function initialForm(type: ActionType, action?: EmployeeAction | null): Form {
  if (action) {
    return {
      action_date: action.action_date,
      subject: action.subject,
      details: action.details,
      start_date: action.start_date ?? "",
      end_date: action.end_date ?? "",
      pay_percent: String(action.pay_percent),
      days: action.days ?? "",
      amount: action.amount ?? "",
      payroll_month: action.payroll_month?.slice(0, 7) ?? "",
      investigation_at: action.investigation_at?.slice(0, 16) ?? "",
      investigator: action.investigator,
      termination_reason: action.termination_reason,
      disable_login: action.disable_login,
      new_designation: action.new_designation ?? "",
      new_department: action.new_department ?? "",
      new_salary: action.new_salary ?? "",
      visible_to_employee: action.visible_to_employee,
    };
  }
  const d = today();
  return {
    action_date: d,
    subject: "",
    details: "",
    start_date: d,
    end_date: addDays(d, type === "PRECAUTIONARY_SUSPENSION" ? 6 : 2),
    // promotion: effective date
    pay_percent: type === "SUSPENSION" ? "0" : "100",
    days: "1",
    amount: "",
    payroll_month: d.slice(0, 7),
    investigation_at: "",
    investigator: "",
    termination_reason: "",
    disable_login: true,
    new_designation: "",
    new_department: "",
    new_salary: "",
    visible_to_employee: true,
    suspend: false,
    suspend_start: d,
    suspend_end: addDays(d, 6),
  };
}

/** Only the fields that matter for `type`, in the API's shape. */
function toPayload(type: ActionType, f: Form): ActionPayload {
  const s = (k: string) => (f[k] as string) ?? "";
  const p: ActionPayload = {
    action_date: s("action_date"),
    subject: s("subject"),
    details: s("details"),
    visible_to_employee: Boolean(f.visible_to_employee),
  };
  if (type === "INVESTIGATION") {
    p.investigation_at = s("investigation_at") || null;
    p.investigator = s("investigator");
    if (f.suspend) p.suspend = { start_date: s("suspend_start"), end_date: s("suspend_end") };
  }
  if (SUSPENSIONS.includes(type)) {
    p.start_date = s("start_date");
    p.end_date = s("end_date");
    if (type === "SUSPENSION") p.pay_percent = Number(s("pay_percent") || 0);
  }
  if (type === "DEDUCTION") {
    p.days = s("days");
    p.payroll_month = s("payroll_month") ? `${s("payroll_month")}-01` : null;
  }
  if (type === "REWARD") {
    p.amount = s("amount");
    p.payroll_month = s("payroll_month") ? `${s("payroll_month")}-01` : null;
  }
  if (JOB_CHANGES.includes(type)) {
    p.start_date = s("start_date");
    p.new_designation = s("new_designation") || null;
    p.new_department = s("new_department") || null;
    p.new_salary = s("new_salary") || null;
  }
  if (type === "TERMINATION") {
    p.termination_reason = s("termination_reason");
    p.end_date = s("end_date");
    p.disable_login = Boolean(f.disable_login);
  }
  return p;
}

/** Inputs specific to an action type (shared by the new-action and close-investigation dialogs). */
function TypeFields({ type, form, set, creating }: { type: ActionType; form: Form; set: (k: string, v: string | boolean) => void; creating: boolean }) {
  const t = useTranslations("Actions");
  const v = (k: string) => (form[k] as string) ?? "";
  const input = (k: string, label: string, type_ = "text", extra: Record<string, unknown> = {}) => (
    <Field label={label} hint={extra.hint as string | undefined}>
      {type_ === "date" ? (
        <DateInput value={v(k)} onChange={(x) => set(k, x)} required={Boolean(extra.required)}
          min={(extra.min as string | undefined) || undefined} max={extra.max as string | undefined} />
      ) : (
        <Input type={type_} value={v(k)} onChange={(e) => set(k, e.target.value)} required={Boolean(extra.required)}
          min={extra.min as string | undefined} max={extra.max as string | undefined} step={extra.step as string | undefined} />
      )}
    </Field>
  );
  return (
    <>
      {type === "INVESTIGATION" && (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("investigationAt")}><DateTimeInput value={v("investigation_at")} onChange={(x) => set("investigation_at", x)} /></Field>
            {input("investigator", t("investigator"))}
          </div>
          {creating && (
            <div className="space-y-3 rounded-lg border border-white/10 p-3">
              <Checkbox label={t("suspendToo")} checked={Boolean(form.suspend)} onChange={(e) => set("suspend", e.target.checked)} />
              {Boolean(form.suspend) && (
                <div className="grid gap-4 sm:grid-cols-2">
                  {input("suspend_start", t("from"), "date", { required: true })}
                  {input("suspend_end", t("to"), "date", { required: true, min: v("suspend_start"), hint: t("precautionaryHint") })}
                </div>
              )}
            </div>
          )}
        </>
      )}
      {SUSPENSIONS.includes(type) && (
        <div className="grid gap-4 sm:grid-cols-3">
          {input("start_date", t("from"), "date", { required: true })}
          {input("end_date", t("to"), "date", {
            required: true, min: v("start_date"),
            hint: type === "PRECAUTIONARY_SUSPENSION" ? t("precautionaryHint") : undefined,
          })}
          {type === "SUSPENSION" && (
            <Field label={t("payPercent")}>
              <Select value={v("pay_percent")} onChange={(e) => set("pay_percent", e.target.value)}>
                {["0", "25", "50", "75", "100"].map((p) => <option key={p} value={p}>{p}%</option>)}
              </Select>
            </Field>
          )}
        </div>
      )}
      {type === "DEDUCTION" && (
        <div className="grid gap-4 sm:grid-cols-2">
          {input("days", t("deductionDays"), "number", { required: true, min: "0.5", max: "5", step: "0.5", hint: t("deductionHint") })}
          {input("payroll_month", t("payrollMonth"), "month", { required: true })}
        </div>
      )}
      {type === "REWARD" && (
        <div className="grid gap-4 sm:grid-cols-2">
          {input("amount", t("rewardAmount"), "number", { required: true, min: "1", step: "0.01" })}
          {input("payroll_month", t("payrollMonth"), "month", { required: true })}
        </div>
      )}
      {JOB_CHANGES.includes(type) && <PromotionFields type={type} form={form} set={set} creating={creating} />}
      {type === "TERMINATION" && (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("terminationReason")}>
              <Select required value={v("termination_reason")} onChange={(e) => set("termination_reason", e.target.value)}>
                <option value="">—</option>
                {REASONS.map((r) => <option key={r} value={r}>{t(`reasons.${r}`)}</option>)}
              </Select>
            </Field>
            {input("end_date", t("lastDay"), "date", { required: true, hint: t("lastDayHint") })}
          </div>
          <Checkbox label={t("disableLogin")} checked={Boolean(form.disable_login)} onChange={(e) => set("disable_login", e.target.checked)} />
        </>
      )}
    </>
  );
}

/** New job title (required), department and basic salary (optional), effective date. */
function PromotionFields({ type, form, set, creating }: { type: ActionType; form: Form; set: (k: string, v: string | boolean) => void; creating: boolean }) {
  const t = useTranslations("Actions");
  const { can } = useAuth();
  const { data: designations } = useQuery({ queryKey: ["designations"], queryFn: employeeService.getDesignations });
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const v = (k: string) => (form[k] as string) ?? "";
  // fixed once recorded: cancel and record a new promotion instead
  const locked = !creating;
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("newJob")}>
          <Select required disabled={locked} value={v("new_designation")} onChange={(e) => set("new_designation", e.target.value)}>
            <option value="">—</option>
            <TitleOptions designations={designations?.results ?? []} />
          </Select>
        </Field>
        <Field label={t("newDepartment")} hint={t("newDepartmentHint")}>
          <Select disabled={locked} value={v("new_department")} onChange={(e) => set("new_department", e.target.value)}>
            <option value="">{t("sameDepartment")}</option>
            {departments?.results.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
        </Field>
        <Field label={t("effectiveFrom")} hint={t("effectiveHint")}>
          <DateInput required disabled={locked} value={v("start_date")} onChange={(d) => set("start_date", d)} />
        </Field>
        {/* by law a demotion keeps the pay */}
        {type === "DEMOTION" ? (
          <p className="self-end rounded-lg bg-white/[0.03] px-3 py-2 text-xs text-slate-400">{t("demotionKeepsPay")}</p>
        ) : can("employees.sensitive.view") && (
          <Field label={t("newSalary")} hint={t("newSalaryHint")}>
            <Input type="number" min="1" step="0.01" disabled={locked} value={v("new_salary")} onChange={(e) => set("new_salary", e.target.value)} />
          </Field>
        )}
      </div>
      {locked && <p className="text-xs text-slate-500">{t("promotionLocked")}</p>}
    </>
  );
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ["employee-actions"] });
    qc.invalidateQueries({ queryKey: ["employees"] });
  };
}

/** New action (employee given or picked) or edit of an existing one. */
export function ActionDialog({
  employee,
  type: initialType,
  action,
  onClose,
}: {
  employee?: { id: string; full_name: string } | null;
  type?: ActionType;
  action?: EmployeeAction | null;
  onClose: () => void;
}) {
  const t = useTranslations("Actions");
  const tApp = useTranslations("App");
  const invalidate = useInvalidate();
  const [type, setType] = useState<ActionType>(action?.action_type ?? initialType ?? "INVESTIGATION");
  const [employeeId, setEmployeeId] = useState(action?.employee ?? employee?.id ?? "");
  const [form, setForm] = useState<Form>(() => initialForm(type, action));
  const [error, setError] = useState<string | null>(null);
  const set = (k: string, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }));
  const editing = Boolean(action);

  const save = useMutation({
    mutationFn: () => {
      const payload = toPayload(type, form);
      return editing
        ? actionService.update(action!.id, JOB_CHANGES.includes(type)
            ? { action_date: payload.action_date, subject: payload.subject, details: payload.details,
                visible_to_employee: payload.visible_to_employee }
            : { ...payload, suspend: undefined })
        : actionService.create({ ...payload, employee: employeeId, action_type: type });
    },
    onSuccess: () => {
      invalidate();
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  const name = action?.employee_name ?? employee?.full_name;
  const title = editing ? `${tApp("edit")} · ${action!.reference}` : `${t(`types.${type}`)}${name ? ` · ${name}` : ""}`;

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={title} className="max-w-2xl">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); save.mutate(); }}>
          <FormError message={error} />
          {!editing && (
            <div className="grid gap-4 sm:grid-cols-2">
              {!employee && (
                <Field label={tApp("employee")}>
                  <EmployeeSelect required value={employeeId} onChange={setEmployeeId} />
                </Field>
              )}
              <Field label={t("actionType")}>
                <Select value={type} onChange={(e) => { const next = e.target.value as ActionType; setType(next); setForm((f) => ({ ...initialForm(next), subject: f.subject, details: f.details })); }}>
                  {ACTION_GROUPS.map((g) => (
                    <optgroup key={g.key} label={t(g.key)}>
                      {g.types.map((x) => <option key={x} value={x}>{t(`types.${x}`)}</option>)}
                    </optgroup>
                  ))}
                </Select>
              </Field>
            </div>
          )}
          <p className="rounded-lg bg-white/[0.03] px-3 py-2 text-xs leading-relaxed text-slate-400">{t(`hints.${type}`)}</p>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label={t("actionDate")}>
              <DateInput required value={form.action_date as string} onChange={(v) => set("action_date", v)} />
            </Field>
            <Field label={type === "REWARD" ? t("rewardFor") : type === "PROMOTION" ? t("promotionFor") : t("subject")} className="sm:col-span-2">
              <Input required value={form.subject as string} onChange={(e) => set("subject", e.target.value)} />
            </Field>
          </div>
          <TypeFields type={type} form={form} set={set} creating={!editing} />
          {type === "TERMINATION" && employeeId && <OpenCustody employeeId={employeeId} lastDay={(form.end_date as string) || ""} />}
          <Field label={t("details")}>
            <Textarea value={form.details as string} onChange={(e) => set("details", e.target.value)} />
          </Field>
          <Checkbox label={t("visibleToEmployee")} checked={Boolean(form.visible_to_employee)} onChange={(e) => set("visible_to_employee", e.target.checked)} />
          <Button type="submit" className="w-full" disabled={save.isPending}>{tApp("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Close an investigation: cleared, or a penalty recorded with it. */
function CloseInvestigationDialog({ action, onClose }: { action: EmployeeAction; onClose: () => void }) {
  const t = useTranslations("Actions");
  const tApp = useTranslations("App");
  const invalidate = useInvalidate();
  const [outcome, setOutcome] = useState<"CLEARED" | "PENALIZED">("CLEARED");
  const [notes, setNotes] = useState("");
  const [penaltyType, setPenaltyType] = useState<ActionType>("WARNING");
  const [form, setForm] = useState<Form>(() => ({ ...initialForm("WARNING"), subject: action.subject }));
  const [error, setError] = useState<string | null>(null);
  const set = (k: string, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }));

  const close = useMutation({
    mutationFn: () =>
      actionService.close(action.id, outcome, notes,
        outcome === "PENALIZED" ? { ...toPayload(penaltyType, form), action_type: penaltyType } : undefined),
    onSuccess: () => {
      invalidate();
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`${t("closeInvestigation")} · ${action.reference}`} description={`${action.employee_name} — ${action.subject}`} className="max-w-2xl">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); close.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-2 sm:grid-cols-2">
            {(["CLEARED", "PENALIZED"] as const).map((o) => (
              <label key={o} className={`flex cursor-pointer items-center gap-2 rounded-lg border p-3 text-sm ${outcome === o ? "border-violet-500/60 bg-violet-500/10 text-white" : "border-white/10 text-slate-300"}`}>
                <input type="radio" name="outcome" className="accent-violet-600" checked={outcome === o} onChange={() => setOutcome(o)} />
                {t(`outcomes.${o}`)}
              </label>
            ))}
          </div>
          <Field label={t("outcomeNotes")}>
            <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} />
          </Field>
          {action.children.some((c) => c.action_type === "PRECAUTIONARY_SUSPENSION" && c.status === "OPEN") && (
            <p className="text-xs text-amber-300">{t("endsSuspension")}</p>
          )}
          {outcome === "PENALIZED" && (
            <div className="space-y-4 rounded-lg border border-white/10 p-3">
              <div className="grid gap-4 sm:grid-cols-3">
                <Field label={t("penalty")}>
                  <Select value={penaltyType} onChange={(e) => { const next = e.target.value as ActionType; setPenaltyType(next); setForm((f) => ({ ...initialForm(next), subject: f.subject })); }}>
                    {PENALTIES.map((x) => <option key={x} value={x}>{t(`types.${x}`)}</option>)}
                  </Select>
                </Field>
                <Field label={t("subject")} className="sm:col-span-2">
                  <Input required value={form.subject as string} onChange={(e) => set("subject", e.target.value)} />
                </Field>
              </div>
              <TypeFields type={penaltyType} form={form} set={set} creating={false} />
            </div>
          )}
          <Button type="submit" className="w-full" disabled={close.isPending}>{t("closeInvestigation")}</Button>
          <Button type="button" variant="ghost" className="w-full" onClick={onClose}>{tApp("cancel")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** One-field confirmation: return date (end suspension) or reason (cancel). */
function ConfirmDialog({ action, mode, onClose }: { action: EmployeeAction; mode: "lift" | "cancel"; onClose: () => void }) {
  const t = useTranslations("Actions");
  const tApp = useTranslations("App");
  const invalidate = useInvalidate();
  const [value, setValue] = useState(mode === "lift" ? today() : "");
  const [error, setError] = useState<string | null>(null);
  const run = useMutation({
    mutationFn: () => (mode === "lift" ? actionService.lift(action.id, value) : actionService.cancel(action.id, value)),
    onSuccess: () => {
      invalidate();
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent
        title={`${mode === "lift" ? t("lift") : t("cancelAction")} · ${action.reference}`}
        description={mode === "cancel" ? t("confirmCancel") : t("liftHint")}
      >
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); run.mutate(); }}>
          <FormError message={error} />
          {mode === "lift" ? (
            <Field label={t("returnDate")}>
              <DateInput required value={value} min={action.start_date ?? undefined} onChange={(v) => setValue(v)} />
            </Field>
          ) : (
            <Field label={t("cancelReason")}>
              <Textarea value={value} onChange={(e) => setValue(e.target.value)} />
            </Field>
          )}
          <div className="flex gap-2">
            <Button type="submit" className="flex-1" variant={mode === "cancel" ? "destructive" : "default"} disabled={run.isPending}>
              {mode === "lift" ? t("lift") : t("cancelAction")}
            </Button>
            <Button type="button" variant="ghost" onClick={onClose}>{tApp("cancel")}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Period / days / amount / reason — what the action actually does. */
function ActionValue({ a }: { a: EmployeeAction }) {
  const t = useTranslations("Actions");
  if (SUSPENSIONS.includes(a.action_type) && a.start_date) {
    return (
      <span className="space-y-0.5">
        {/* <bdi>: Latin dates inside Arabic text would otherwise be reordered */}
        <bdi className="block">{formatDate(a.start_date)} – {formatDate(a.end_date ?? a.start_date)}</bdi>
        <span className="block text-xs text-slate-500">
          {t("nDays", { n: a.period_days ?? 0 })}
          {a.action_type === "SUSPENSION" && <> · {t("pay", { p: a.pay_percent })}</>}
        </span>
      </span>
    );
  }
  if (a.action_type === "DEDUCTION") return <span>{t("nDays", { n: Number(a.days ?? 0) })} · <bdi>{month(a.payroll_month)}</bdi></span>;
  if (a.action_type === "REWARD") return <span><bdi>{a.amount ? Number(a.amount).toLocaleString() : "***"}</bdi> · <bdi>{month(a.payroll_month)}</bdi></span>;
  if (JOB_CHANGES.includes(a.action_type)) {
    return (
      <span className="space-y-0.5">
        <span className="block">
          {a.previous_designation_title ?? a.designation_title} {t("arrow")} <span className="font-medium text-white">{a.new_designation_title}</span>
        </span>
        <span className="block text-xs text-slate-500">
          {t("effectiveFrom")} <bdi>{formatDate(a.start_date)}</bdi>
          {a.new_department_name && <> · {a.new_department_name}</>}
          {a.new_salary && <> · <bdi>{Number(a.new_salary).toLocaleString()}</bdi></>}
        </span>
      </span>
    );
  }
  if (a.action_type === "TERMINATION") {
    return <span>{a.termination_reason ? t(`reasons.${a.termination_reason}`) : ""} · {t("lastDay")} <bdi>{formatDate(a.end_date)}</bdi></span>;
  }
  if (a.action_type === "INVESTIGATION") {
    if (a.outcome) return <span>{t(`outcomes.${a.outcome}`)}</span>;
    return <span>{a.investigation_at ? `${t("session")} ${formatDate(a.investigation_at)} ${formatTime(a.investigation_at)}` : "—"}</span>;
  }
  return <span className="text-slate-500">—</span>;
}

type Pending = { kind: "edit" | "close" | "lift" | "cancel"; action: EmployeeAction } | null;

/** Paged list of actions with their buttons (letter, minutes, close, end, cancel, edit). */
export function ActionsTable({ filters, showEmployee = true }: { filters: ActionFilters; showEmployee?: boolean }) {
  const t = useTranslations("Actions");
  const tApp = useTranslations("App");
  const locale = useLocale();
  const { can } = useAuth();
  const manage = can("employees.actions.manage");
  const [page, setPage] = useState(1);
  const [pending, setPending] = useState<Pending>(null);
  const pageSize = 20;

  const { data, isLoading } = useQuery({
    queryKey: ["employee-actions", filters, page],
    queryFn: () => actionService.list({ ...filters, page, page_size: pageSize }),
  });

  const columns: Column<EmployeeAction>[] = [
    {
      key: "ref",
      header: t("ref"),
      render: (a) => (
        <div>
          <span className="font-mono text-xs font-semibold text-violet-400">{a.reference}</span>
          {a.parent_reference && <p className="text-[11px] text-slate-500">{t("fromInvestigation")} {a.parent_reference}</p>}
        </div>
      ),
    },
    ...(showEmployee
      ? [{
          key: "employee",
          header: tApp("employee"),
          render: (a: EmployeeAction) => (
            <div>
              <p className="font-medium text-white">{a.employee_name}</p>
              <p className="text-xs text-slate-500">{a.employee_code} · {a.department_name}</p>
            </div>
          ),
        }]
      : []),
    { key: "type", header: t("actionType"), render: (a) => <span className="font-medium text-white">{t(`types.${a.action_type}`)}</span> },
    { key: "date", header: t("actionDate"), render: (a) => formatDate(a.action_date) },
    { key: "subject", header: t("subject"), render: (a) => <span className="line-clamp-2 max-w-64">{a.subject}</span> },
    { key: "value", header: t("value"), render: (a) => <ActionValue a={a} /> },
    { key: "status", header: tApp("status"), render: (a) => <StatusBadge status={a.status} /> },
    {
      key: "actions",
      header: "",
      render: (a) => (
        <div className="flex items-center gap-0.5">
          <PdfButton onDownload={() => actionService.letter(a, locale)} />
          {a.action_type === "INVESTIGATION" && (
            <Button size="icon" variant="ghost" className="h-8 w-8" title={t("minutes")} onClick={() => actionService.minutes(a, locale)}>
              <FileSignature className="h-4 w-4" />
            </Button>
          )}
          {manage && a.status !== "CANCELLED" && (
            <>
              {a.action_type === "INVESTIGATION" && a.status === "OPEN" && (
                <Button size="icon" variant="ghost" className="h-8 w-8 text-emerald-400" title={t("closeInvestigation")} onClick={() => setPending({ kind: "close", action: a })}>
                  <CheckCircle2 className="h-4 w-4" />
                </Button>
              )}
              {SUSPENSIONS.includes(a.action_type) && a.status === "OPEN" && (
                <Button size="icon" variant="ghost" className="h-8 w-8 text-sky-400" title={t("lift")} onClick={() => setPending({ kind: "lift", action: a })}>
                  <PlayCircle className="h-4 w-4" />
                </Button>
              )}
              <Button size="icon" variant="ghost" className="h-8 w-8" title={tApp("edit")} onClick={() => setPending({ kind: "edit", action: a })}>
                <Pencil className="h-4 w-4" />
              </Button>
              <Button size="icon" variant="ghost" className="h-8 w-8 hover:text-red-400" title={t("cancelAction")} onClick={() => setPending({ kind: "cancel", action: a })}>
                <Ban className="h-4 w-4" />
              </Button>
            </>
          )}
        </div>
      ),
    },
  ];

  const done = () => setPending(null);
  return (
    <>
      <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={pageSize}
        onPageChange={setPage} isLoading={isLoading} emptyMessage={t("none")} />
      {pending?.kind === "edit" && <ActionDialog action={pending.action} onClose={done} />}
      {pending?.kind === "close" && <CloseInvestigationDialog action={pending.action} onClose={done} />}
      {(pending?.kind === "lift" || pending?.kind === "cancel") && <ConfirmDialog action={pending.action} mode={pending.kind} onClose={done} />}
    </>
  );
}

/** Dropdown of the action types, grouped (investigation / penalties / other). */
export function NewActionMenu({ onPick, children, extra, showTypes = true }: { onPick: (type: ActionType) => void; children: React.ReactNode; extra?: React.ReactNode; showTypes?: boolean }) {
  const t = useTranslations("Actions");
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>{children}</DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="max-h-[70vh] w-60 overflow-y-auto border-slate-800 bg-slate-900 text-slate-300">
        {showTypes && ACTION_GROUPS.map((g, i) => (
          <div key={g.key}>
            {i > 0 && <DropdownMenuSeparator className="bg-white/[0.06]" />}
            <DropdownMenuLabel className="text-[11px] font-medium text-slate-500">{t(g.key)}</DropdownMenuLabel>
            {g.types.map((x) => (
              <DropdownMenuItem key={x} onClick={() => onPick(x)} className={x === "TERMINATION" ? "text-red-400" : ""}>
                {t(`types.${x}`)}
              </DropdownMenuItem>
            ))}
          </div>
        ))}
        {extra}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** An employee's action history with a "new action" menu. */
export function EmployeeActionsDialog({ employee, onClose }: { employee: { id: string; full_name: string; employee_code: string; employment_status: string }; onClose: () => void }) {
  const t = useTranslations("Actions");
  const { can } = useAuth();
  const [creating, setCreating] = useState<ActionType | null>(null);
  return (
    <Dialog open onOpenChange={(o) => !o && !creating && onClose()}>
      <DialogContent title={`${t("history")} · ${employee.full_name}`} className="max-w-6xl">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm text-slate-400">
            <span className="font-mono text-xs text-violet-400" dir="ltr">{employee.employee_code}</span>
            <StatusBadge status={employee.employment_status} />
          </div>
          {can("employees.actions.manage") && (
            <NewActionMenu onPick={setCreating}>
              <Button size="sm"><Gavel className="h-4 w-4" /> {t("newAction")}</Button>
            </NewActionMenu>
          )}
        </div>
        <ActionsTable filters={{ employee: employee.id }} showEmployee={false} />
        {creating && <ActionDialog employee={employee} type={creating} onClose={() => setCreating(null)} />}
      </DialogContent>
    </Dialog>
  );
}

/** Small badge next to an employee under investigation. */
export function InvestigationBadge({ count }: { count?: number }) {
  const t = useTranslations("Actions");
  if (!count) return null;
  return <Badge variant="warning" className="text-[10px]">{t("underInvestigation")}</Badge>;
}

/** Custody the employee still holds: it must be back before the end of service takes effect. */
function OpenCustody({ employeeId, lastDay }: { employeeId: string; lastDay: string }) {
  const t = useTranslations("Actions");
  const { can } = useAuth();
  const { data } = useQuery({
    queryKey: ["asset-history", "open", employeeId],
    queryFn: () => orgService.assignments({ employee: employeeId, is_current: true, page_size: 100 }),
    enabled: can("assets.custody.view", "assets.cash.view"),
  });
  const held = data?.results ?? [];
  if (!held.length) return null;
  const now = Boolean(lastDay) && lastDay <= today();
  return (
    <div className={`space-y-2 rounded-lg border p-3 text-sm ${now ? "border-red-500/30 bg-red-500/10 text-red-200" : "border-amber-500/30 bg-amber-500/10 text-amber-200"}`}>
      <p className="font-medium">{t(now ? "custodyBlocksNow" : "custodyBeforeLastDay", { count: held.length })}</p>
      <ul className="space-y-1">
        {held.map((a) => (
          <li key={a.id} className="flex flex-wrap items-center gap-x-2 text-xs">
            <span className="font-mono" dir="ltr">{a.asset_tag}</span>
            <span>{a.asset_name}</span>
            {a.amount !== null && <span>· {formatCurrency(a.amount)}</span>}
            <span className="opacity-70">· {t("custodySince", { date: formatDate(a.assigned_date) })}</span>
          </li>
        ))}
      </ul>
      <Link href="/dashboard/assets" className="inline-block text-xs underline underline-offset-2">{t("custodyGoTo")}</Link>
    </div>
  );
}
