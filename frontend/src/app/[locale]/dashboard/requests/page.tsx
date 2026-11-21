"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { ClipboardList, FileDown, Pencil, Plus, Send } from "lucide-react";
import { EmptyState, LoadingRows, PageHeader, StatusBadge } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { EmployeeSelect } from "@/components/common/employee-select";
import { BlankFormLink, ExportButtons, PdfButton } from "@/components/common/download-buttons";
import { ReviewActions } from "@/components/common/review-actions";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Checkbox, Field, FormError, Select, Textarea } from "@/components/ui/form";
import { TimeInput } from "@/components/ui/time-input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { requestService, type RequestPayload } from "@/services/requests";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { formatCurrency, formatDate, formatTime, inputTime, num } from "@/lib/utils";
import type { EmployeeRequest, RequestType } from "@/types";

const TYPES: RequestType[] = [
  "PERMISSION",
  "MISSION",
  "WORK_FROM_HOME",
  "ATTENDANCE_CORRECTION",
  "SALARY_ADVANCE",
  "SALARY_INCREASE",
  "SALARY_CERTIFICATE",
  "EXPERIENCE_LETTER",
  "OTHER",
];
const REASON_REQUIRED: RequestType[] = ["ATTENDANCE_CORRECTION", "SALARY_ADVANCE", "SALARY_INCREASE", "OTHER"];
const PAGE_SIZE = 25;

type FormState = Record<string, string>;
const EMPTY: FormState = { permission_kind: "LATE_ARRIVAL", installments: "1" };

function firstOfNextMonth() {
  const d = new Date();
  const next = new Date(d.getFullYear(), d.getMonth() + 1, 1);
  return `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, "0")}-01`;
}

/** Form values from an existing request (for editing). */
function formFrom(r: EmployeeRequest): FormState {
  return {
    ...EMPTY,
    start_date: r.start_date ?? "",
    end_date: r.end_date ?? "",
    from_time: r.from_time?.slice(0, 5) ?? "",
    to_time: r.to_time?.slice(0, 5) ?? "",
    permission_kind: r.permission_kind || "LATE_ARRIVAL",
    corrected_check_in: inputTime(r.corrected_check_in),
    corrected_check_out: inputTime(r.corrected_check_out),
    destination: r.destination ?? "",
    amount: r.amount != null ? String(num(r.amount)) : "",
    installments: String(r.installments || 1),
    addressed_to: r.addressed_to ?? "",
    reason: r.reason ?? "",
  };
}

function buildPayload(type: RequestType, form: FormState): RequestPayload {
  const payload: RequestPayload = { request_type: type, reason: form.reason ?? "" };
  const copy = (...keys: (keyof RequestPayload)[]) =>
    keys.forEach((k) => form[k] && ((payload as Record<string, unknown>)[k] = form[k]));
  if (type === "PERMISSION") copy("start_date", "from_time", "to_time", "permission_kind");
  if (type === "MISSION") copy("start_date", "end_date", "destination");
  if (type === "WORK_FROM_HOME") copy("start_date", "end_date");
  if (type === "ATTENDANCE_CORRECTION") {
    copy("start_date");
    if (form.corrected_check_in) payload.corrected_check_in = new Date(`${form.start_date}T${form.corrected_check_in}`).toISOString();
    if (form.corrected_check_out) payload.corrected_check_out = new Date(`${form.start_date}T${form.corrected_check_out}`).toISOString();
  }
  if (type === "SALARY_ADVANCE") {
    copy("amount");
    payload.installments = Number(form.installments || 1);
  }
  if (type === "SALARY_INCREASE") copy("amount", "start_date");
  if (["SALARY_CERTIFICATE", "EXPERIENCE_LETTER"].includes(type)) copy("addressed_to");
  return payload;
}

export default function RequestsPage() {
  const t = useTranslations("App");
  const { user, can } = useAuth();
  const approver = can("requests.all.approve", "team.members.approve");
  const viewer = can("requests.all.view", "team.members.view");
  const hasProfile = Boolean(user?.employee_id);
  const [adding, setAdding] = useState(false);

  return (
    <div className="space-y-8">
      <PageHeader
        title={t("requests")}
        subtitle={t("requestsSubtitle")}
        icon={ClipboardList}
        actions={can("requests.all.approve") && (
          <Button onClick={() => setAdding(true)}><Plus className="h-4 w-4" /> {t("addRequestForEmployee")}</Button>
        )}
      />
      {adding && <RequestDialog onClose={() => setAdding(false)} />}
      <Tabs key={hasProfile ? "mine" : "approvals"} defaultValue={hasProfile ? "mine" : "approvals"}>
        <TabsList className="mb-4 bg-slate-900/60">
          {hasProfile && <TabsTrigger value="mine">{t("myRequests")}</TabsTrigger>}
          {approver && <TabsTrigger value="approvals">{t("approvals")}</TabsTrigger>}
          {viewer && <TabsTrigger value="all">{t("allRequests")}</TabsTrigger>}
        </TabsList>
        {hasProfile && (
          <TabsContent value="mine">
            <div className="grid gap-6 lg:grid-cols-5">
              <div className="lg:col-span-2"><RequestForm /></div>
              <div className="lg:col-span-3"><MyRequests /></div>
            </div>
          </TabsContent>
        )}
        {approver && (
          <TabsContent value="approvals"><Approvals /></TabsContent>
        )}
        {viewer && (
            <TabsContent value="all"><AllRequests /></TabsContent>
        )}
      </Tabs>
    </div>
  );
}

function RequestDetails({ r }: { r: EmployeeRequest }) {
  const t = useTranslations("App");
  const parts: string[] = [];
  if (r.request_type === "PERMISSION") parts.push(`${formatDate(r.start_date)} ${formatTime(r.from_time)}–${formatTime(r.to_time)} (${r.duration_minutes} ${t("minutes")})`);
  if (["MISSION", "WORK_FROM_HOME"].includes(r.request_type)) parts.push(`${formatDate(r.start_date)} → ${formatDate(r.end_date)}`);
  if (r.destination) parts.push(r.destination);
  if (r.request_type === "ATTENDANCE_CORRECTION")
    parts.push(`${formatDate(r.start_date)} · ${t("checkIn")} ${formatTime(r.corrected_check_in)} · ${t("checkOut")} ${formatTime(r.corrected_check_out)}`);
  if (r.request_type === "SALARY_ADVANCE") parts.push(`${formatCurrency(r.amount)} / ${r.installments} ${t("installments")}`);
  if (r.request_type === "SALARY_INCREASE") {
    if (r.amount != null) parts.push(`+${formatCurrency(r.amount)}`);
    parts.push(`${t("increaseFrom")} ${formatDate(r.start_date)}`);
    if (r.current_salary != null && r.amount != null)
      parts.push(`${t("salaryNow", { amount: formatCurrency(r.current_salary) })} → ${t("salaryAfter", { amount: formatCurrency(num(r.current_salary) + num(r.amount)) })}`);
  }
  if (r.addressed_to) parts.push(`${t("addressedTo")}: ${r.addressed_to}`);
  return <p className="text-sm text-slate-300">{parts.join(" · ")}</p>;
}

function EnteredBy({ r }: { r: EmployeeRequest }) {
  const t = useTranslations("App");
  if (!r.entered_by_hr) return null;
  return <p className="text-[11px] text-violet-300">{t("enteredBy", { name: r.created_by_name ?? "" })}</p>;
}

/** Type-specific inputs, shared by the employee's form and HR's dialog. */
function RequestFields({ type, form, setForm }: { type: RequestType; form: FormState; setForm: React.Dispatch<React.SetStateAction<FormState>> }) {
  const t = useTranslations("App");
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));
  const date = (k: string, label: string) => (
    <Field label={label}><DateInput required value={form[k] ?? ""} onChange={(v) => setForm((f) => ({ ...f, [k]: v }))} /></Field>
  );
  const time = (k: string, label: string, required = true) => (
    <Field label={label}><TimeInput required={required} value={form[k] ?? ""} onChange={(v) => setForm((f) => ({ ...f, [k]: v }))} /></Field>
  );

  return (
    <>
      {type === "PERMISSION" && (
        <>
          <Field label={t("permissionKind")}>
            <Select value={form.permission_kind} onChange={set("permission_kind")}>
              <option value="LATE_ARRIVAL">{t("lateArrival")}</option>
              <option value="EARLY_LEAVE">{t("earlyLeave")}</option>
              <option value="MID_DAY">{t("midDayExit")}</option>
            </Select>
          </Field>
          {date("start_date", t("date"))}
          <div className="grid gap-4 xl:grid-cols-2">{time("from_time", t("from"))}{time("to_time", t("to"))}</div>
        </>
      )}
      {(type === "MISSION" || type === "WORK_FROM_HOME") && (
        <>
          <div className="grid grid-cols-2 gap-4">{date("start_date", t("from"))}{date("end_date", t("to"))}</div>
          {type === "MISSION" && (
            <Field label={t("destination")}><Input required value={form.destination ?? ""} onChange={set("destination")} /></Field>
          )}
        </>
      )}
      {type === "ATTENDANCE_CORRECTION" && (
        <>
          {date("start_date", t("date"))}
          <div className="grid gap-4 xl:grid-cols-2">{time("corrected_check_in", t("checkIn"), false)}{time("corrected_check_out", t("checkOut"), false)}</div>
        </>
      )}
      {type === "SALARY_ADVANCE" && (
        <div className="grid grid-cols-2 gap-4">
          <Field label={t("amount")}><Input type="number" min="1" step="0.01" required value={form.amount ?? ""} onChange={set("amount")} /></Field>
          <Field label={t("installments")}><Input type="number" min="1" max="24" required value={form.installments ?? "1"} onChange={set("installments")} /></Field>
        </div>
      )}
      {type === "SALARY_INCREASE" && (
        <>
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("increaseAmount")}><Input type="number" min="1" step="0.01" required value={form.amount ?? ""} onChange={set("amount")} /></Field>
            {date("start_date", t("increaseFrom"))}
          </div>
          <p className="text-xs text-slate-500">{t("increaseHint")}</p>
        </>
      )}
      {(type === "SALARY_CERTIFICATE" || type === "EXPERIENCE_LETTER") && (
        <Field label={t("addressedTo")} hint={t("addressedToHint")}>
          <Input value={form.addressed_to ?? ""} onChange={set("addressed_to")} />
        </Field>
      )}
      <Field label={t("reason")}>
        <Textarea required={REASON_REQUIRED.includes(type)} value={form.reason ?? ""} onChange={set("reason")} />
      </Field>
    </>
  );
}

function TypeSelect({ value, onChange }: { value: RequestType; onChange: (type: RequestType) => void }) {
  const t = useTranslations("App");
  const tType = useTranslations("RequestType");
  return (
    <Field label={t("type")}>
      <Select value={value} onChange={(e) => onChange(e.target.value as RequestType)}>
        {TYPES.map((x) => <option key={x} value={x}>{tType(x)}</option>)}
      </Select>
    </Field>
  );
}

/** A raise usually starts on the 1st of next month. */
const withTypeDefaults = (type: RequestType) => (f: FormState): FormState =>
  type === "SALARY_INCREASE" && !f.start_date ? { ...f, start_date: firstOfNextMonth() } : f;

function RequestForm() {
  const t = useTranslations("App");
  const locale = useLocale();
  const qc = useQueryClient();
  const [type, setType] = useState<RequestType>("PERMISSION");
  const [form, setForm] = useState<FormState>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState(false);

  const mutation = useMutation({
    mutationFn: () => requestService.create(buildPayload(type, form)),
    onSuccess: () => {
      setError(null);
      setOk(true);
      setForm(EMPTY);
      qc.invalidateQueries({ queryKey: ["requests"] });
    },
    onError: (e) => {
      setOk(false);
      setError(apiErrorMessage(e));
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("newRequest")}</CardTitle>
        <BlankFormLink onDownload={() => requestService.blankForm(type, locale)} />
      </CardHeader>
      <CardContent>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); mutation.mutate(); }}>
          <FormError message={error} />
          {ok && <p className="rounded-lg bg-emerald-500/10 p-3 text-sm text-emerald-400">{t("requestSubmitted")}</p>}
          <TypeSelect value={type} onChange={(x) => { setType(x); setForm(withTypeDefaults(x)); setOk(false); setError(null); }} />
          <RequestFields type={type} form={form} setForm={setForm} />
          <Button type="submit" className="w-full" disabled={mutation.isPending}>
            <Send className="h-4 w-4 rtl:rotate-180" /> {t("submit")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

/** HR: file a request for an employee, or edit one before final approval. */
function RequestDialog({ req, onClose }: { req?: EmployeeRequest; onClose: () => void }) {
  const t = useTranslations("App");
  const tType = useTranslations("RequestType");
  const qc = useQueryClient();
  const [type, setType] = useState<RequestType>(req?.request_type ?? "PERMISSION");
  const [employee, setEmployee] = useState(req?.employee ?? "");
  const [approveNow, setApproveNow] = useState(true);
  const [form, setForm] = useState<FormState>(req ? formFrom(req) : EMPTY);
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () => {
      const payload = buildPayload(type, form);
      if (req) {
        delete payload.request_type;
        return requestService.update(req.id, payload);
      }
      return requestService.create({ ...payload, employee, approve_now: approveNow });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["requests"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={req ? t("editRequest") : t("addRequestForEmployee")} description={req ? t("editRequestHint") : t("addRequestHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("employee")}>
            {req ? (
              <p className="rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-sm text-white">
                {req.employee_name} <span className="text-xs text-slate-500">{req.employee_code}</span>
                <span className="ms-2 text-xs text-violet-300">· {tType(req.request_type)}</span>
              </p>
            ) : (
              <EmployeeSelect required value={employee} onChange={setEmployee} />
            )}
          </Field>
          {!req && <TypeSelect value={type} onChange={(x) => { setType(x); setForm(withTypeDefaults(x)); setError(null); }} />}
          <RequestFields type={type} form={form} setForm={setForm} />
          {!req && (
            <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
              <Checkbox label={t("approveNow")} checked={approveNow} onChange={(e) => setApproveNow(e.target.checked)} />
              <p className="ms-6 mt-1 text-xs text-slate-500">{t("approveNowHint")}</p>
            </div>
          )}
          <Button type="submit" className="w-full" disabled={save.isPending}>
            {req ? t("saveChanges") : t("add")}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function MyRequests() {
  const t = useTranslations("App");
  const locale = useLocale();
  const tType = useTranslations("RequestType");
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["requests", "mine"], queryFn: () => requestService.mine({ page_size: 50 }) });
  const cancel = useMutation({ mutationFn: requestService.cancel, onSuccess: () => qc.invalidateQueries({ queryKey: ["requests"] }) });

  return (
    <Card>
      <CardHeader><CardTitle>{t("myRequests")}</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {isLoading ? (
          <LoadingRows />
        ) : !data?.results.length ? (
          <EmptyState message={t("noRequests")} />
        ) : (
          data.results.map((r) => (
            <div key={r.id} className="flex items-start justify-between gap-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
              <div className="space-y-1">
                <p className="font-medium text-white">{tType(r.request_type)}</p>
                <RequestDetails r={r} />
                {r.entered_by_hr && <p className="text-[11px] text-violet-300">{t("enteredByHr")}</p>}
                {r.review_remarks && <p className="text-xs text-slate-500">“{r.review_remarks}”</p>}
                {r.result_file && (
                  <a href={r.result_file} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-violet-400 hover:underline">
                    <FileDown className="h-3 w-3" /> {t("downloadDocument")}
                  </a>
                )}
              </div>
              <div className="flex flex-col items-end gap-2">
                <div className="flex items-center gap-1">
                  <PdfButton onDownload={() => requestService.downloadForm(r, locale)} />
                  <StatusBadge status={r.status} />
                </div>
                <span className="text-[10px] text-slate-600">{formatDate(r.created_at)}</span>
                {r.can_cancel && (
                  <Button size="sm" variant="ghost" className="text-xs hover:text-red-400" onClick={() => window.confirm(t("confirmCancel")) && cancel.mutate(r.id)}>
                    {t("cancelRequest")}
                  </Button>
                )}
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}

function Approvals() {
  const t = useTranslations("App");
  const locale = useLocale();
  const tType = useTranslations("RequestType");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<EmployeeRequest | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["requests", "awaiting"],
    queryFn: () => requestService.list({ awaiting_my_approval: true, page_size: 100 }),
  });
  if (isLoading) return <LoadingRows />;
  if (!data?.results.length) return <EmptyState message={t("nothingToApprove")} />;
  return (
    <div className="space-y-3">
      {editing && <RequestDialog req={editing} onClose={() => setEditing(null)} />}
      {data.results.map((r) => (
        <Card key={r.id}>
          <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <p className="font-medium text-white">{r.employee_name} <span className="text-xs text-slate-500">{r.employee_code}</span></p>
              <p className="text-sm text-violet-300">{tType(r.request_type)}</p>
              <RequestDetails r={r} />
              {r.reason && <p className="text-xs text-slate-500">{r.reason}</p>}
              <EnteredBy r={r} />
              <StatusBadge status={r.status} />
            </div>
            <div className="flex items-center gap-2">
              <PdfButton onDownload={() => requestService.downloadForm(r, locale)} />
              {r.can_edit && (
                <Button size="sm" variant="ghost" onClick={() => setEditing(r)}><Pencil className="h-4 w-4" /> {t("edit")}</Button>
              )}
              <ReviewActions
                onApprove={(remarks) => requestService.approve(r.id, remarks)}
                onReject={(remarks) => requestService.reject(r.id, remarks)}
                onDone={() => qc.invalidateQueries({ queryKey: ["requests"] })}
              />
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function AllRequests() {
  const t = useTranslations("App");
  const tType = useTranslations("RequestType");
  const tStatus = useTranslations("Status");
  const locale = useLocale();
  const [page, setPage] = useState(1);
  const [type, setType] = useState("");
  const [status, setStatus] = useState("");
  const [range, setRange] = useState({ from_date: "", to_date: "" });
  const [editing, setEditing] = useState<EmployeeRequest | null>(null);
  const filters = {
    request_type: type as RequestType | "", status: status || undefined,
    from_date: range.from_date || undefined, to_date: range.to_date || undefined,
  };
  const { data, isLoading } = useQuery({
    queryKey: ["requests", "all", page, filters],
    queryFn: () => requestService.list({ page, page_size: PAGE_SIZE, ...filters }),
  });
  const columns: Column<EmployeeRequest>[] = [
    {
      key: "emp",
      header: t("employee"),
      render: (r) => (
        <div>
          <p className="font-medium text-white">{r.employee_name}</p>
          <EnteredBy r={r} />
        </div>
      ),
    },
    { key: "type", header: t("type"), render: (r) => tType(r.request_type) },
    { key: "details", header: t("details"), render: (r) => <RequestDetails r={r} /> },
    { key: "status", header: t("status"), render: (r) => <StatusBadge status={r.status} /> },
    { key: "created", header: t("submitted"), render: (r) => formatDate(r.created_at) },
    {
      key: "actions",
      header: "",
      className: "w-20",
      render: (r) => (
        <div className="flex items-center gap-1">
          <PdfButton onDownload={() => requestService.downloadForm(r, locale)} />
          {r.can_edit && (
            <Button size="icon" variant="ghost" className="h-8 w-8" title={t("edit")} onClick={() => setEditing(r)}>
              <Pencil className="h-4 w-4" />
            </Button>
          )}
        </div>
      ),
    },
  ];
  return (
    <Card>
      {editing && <RequestDialog req={editing} onClose={() => setEditing(null)} />}
      <CardHeader>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Select value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}>
            <option value="">{t("allTypes")}</option>
            {TYPES.map((x) => <option key={x} value={x}>{tType(x)}</option>)}
          </Select>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">{t("allStatuses")}</option>
            {["PENDING", "MANAGER_APPROVED", "APPROVED", "REJECTED", "CANCELLED"].map((s) => <option key={s} value={s}>{tStatus(s)}</option>)}
          </Select>
          <DateInput title={t("from")} value={range.from_date} onChange={(v) => { setRange({ ...range, from_date: v }); setPage(1); }} />
          <DateInput title={t("to")} value={range.to_date} onChange={(v) => { setRange({ ...range, to_date: v }); setPage(1); }} />
        </div>
        <div className="mt-3">
          <ExportButtons onExport={(output) => requestService.exportReport(filters, output, locale)} />
        </div>
      </CardHeader>
      <CardContent>
        <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} isLoading={isLoading} />
      </CardContent>
    </Card>
  );
}
