"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { CalendarDays, Pencil, Plus, Send } from "lucide-react";
import { EmptyState, LoadingRows, PageHeader, StatusBadge } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { EmployeeSelect } from "@/components/common/employee-select";
import { BlankFormLink, ExportButtons, PdfButton } from "@/components/common/download-buttons";
import { ReviewActions } from "@/components/common/review-actions";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Progress } from "@/components/ui/progress";
import { Checkbox, Field, FormError, Select, Textarea } from "@/components/ui/form";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { leaveService } from "@/services/leaves";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate, num } from "@/lib/utils";
import { ChangeSubstituteButton, CoveringCard, SubstituteLine, SubstitutePicker } from "@/components/leaves/substitute";
import type { LeaveRequest, LeaveType } from "@/types";

const PAGE_SIZE = 25;

export default function LeavesPage() {
  const t = useTranslations("App");
  const { user, can } = useAuth();
  const approver = can("leaves.requests.approve", "team.members.approve");
  const viewer = can("leaves.requests.view", "team.members.view");
  const hasProfile = Boolean(user?.employee_id);
  const typesEditor = can("leaves.types.edit");
  const [adding, setAdding] = useState(false);

  return (
    <div className="space-y-8">
      <PageHeader
        title={t("leaves")}
        subtitle={t("leavesSubtitle")}
        icon={CalendarDays}
        actions={can("leaves.requests.create") && (
          <Button onClick={() => setAdding(true)}><Plus className="h-4 w-4" /> {t("addLeaveForEmployee")}</Button>
        )}
      />
      {adding && <LeaveDialog onClose={() => setAdding(false)} />}
      {hasProfile && <CoveringCard />}
      <Tabs key={hasProfile ? "mine" : "approvals"} defaultValue={hasProfile ? "mine" : "approvals"}>
        <TabsList className="mb-4 bg-slate-900/60">
          {hasProfile && <TabsTrigger value="mine">{t("myLeaves")}</TabsTrigger>}
          {approver && <TabsTrigger value="approvals">{t("approvals")}</TabsTrigger>}
          {viewer && <TabsTrigger value="all">{t("allRequests")}</TabsTrigger>}
          {typesEditor && <TabsTrigger value="types">{t("leaveTypes")}</TabsTrigger>}
        </TabsList>
        {hasProfile && (
          <TabsContent value="mine">
            <MyLeaves />
          </TabsContent>
        )}
        {approver && (
          <TabsContent value="approvals">
              <LeaveApprovals />
            </TabsContent>
        )}
        {viewer && (
            <TabsContent value="all">
              <AllLeaves />
            </TabsContent>
        )}
        {typesEditor && (
          <TabsContent value="types">
            <LeaveTypes />
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}

function MyLeaves() {
  const t = useTranslations("App");
  const locale = useLocale();
  const qc = useQueryClient();
  const { data: balances } = useQuery({ queryKey: ["leave-balances"], queryFn: () => leaveService.getMyBalances() });
  const { data: mine, isLoading } = useQuery({ queryKey: ["leaves", "mine"], queryFn: () => leaveService.getMyRequests({ page_size: 50 }) });
  const cancel = useMutation({
    mutationFn: leaveService.cancelRequest,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["leaves"] });
      qc.invalidateQueries({ queryKey: ["leave-balances"] });
    },
  });

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="space-y-6 lg:col-span-2">
        <Card>
          <CardHeader><CardTitle>{t("leaveBalances")}</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {!balances?.length ? (
              <EmptyState message={t("noBalances")} />
            ) : (
              balances.map((b) => {
                const total = num(b.total_allocated) + num(b.carried_forward);
                return (
                  <div key={b.id}>
                    <div className="mb-1 flex justify-between text-sm">
                      <span className="text-white">{b.leave_type_name}</span>
                      <span className="text-slate-400">{num(b.total_remaining)} / {total} {t("days")}</span>
                    </div>
                    <Progress value={total ? (num(b.total_used) / total) * 100 : 0} className="h-2 bg-white/5" />
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
        <LeaveForm />
      </div>

      <Card className="lg:col-span-3">
        <CardHeader><CardTitle>{t("myRequests")}</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          {isLoading ? (
            <LoadingRows />
          ) : !mine?.results.length ? (
            <EmptyState message={t("noRequests")} />
          ) : (
            mine.results.map((r) => (
              <div key={r.id} className="flex items-start justify-between gap-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
                <div>
                  <p className="font-medium text-white">{r.leave_type_name} · {num(r.total_days)} {t("days")}</p>
                  <p className="text-xs text-slate-400">{formatDate(r.start_date)} → {formatDate(r.end_date)}</p>
                  {r.entered_by_hr && <p className="mt-1 text-[11px] text-violet-300">{t("enteredByHr")}</p>}
                  <SubstituteLine r={r} />
                  {r.substitute_status === "PENDING" && r.status === "PENDING" && <p className="mt-1 text-[11px] text-amber-300/80">{t("waitingForSubstitute")}</p>}
                  {r.review_remarks && <p className="mt-2 text-xs text-slate-500">“{r.review_remarks}”</p>}
                </div>
                <div className="flex flex-col items-end gap-2">
                  <div className="flex items-center gap-1">
                    <PdfButton onDownload={() => leaveService.downloadForm(r, locale)} />
                    <StatusBadge status={r.status} />
                  </div>
                  {(r.substitute_status === "DECLINED" || !r.substitute) && <ChangeSubstituteButton r={r} />}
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
    </div>
  );
}

function LeaveForm() {
  const t = useTranslations("App");
  const locale = useLocale();
  const qc = useQueryClient();
  const { data: types } = useQuery({ queryKey: ["leave-types"], queryFn: leaveService.getTypes });
  const [form, setForm] = useState({ leave_type: "", start_date: "", end_date: "", reason: "", is_half_day: false, substitute: "" });
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const selected = types?.results.find((x) => x.id === form.leave_type);

  const mutation = useMutation({
    mutationFn: () => leaveService.createRequest({ ...form, end_date: form.is_half_day ? form.start_date : form.end_date, substitute: form.substitute || null }, file),
    onSuccess: () => {
      setError(null);
      setOk(true);
      setForm({ leave_type: "", start_date: "", end_date: "", reason: "", is_half_day: false, substitute: "" });
      setFile(null);
      qc.invalidateQueries({ queryKey: ["leaves"] });
      qc.invalidateQueries({ queryKey: ["leave-balances"] });
    },
    onError: (e) => {
      setOk(false);
      setError(apiErrorMessage(e));
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("requestLeave")}</CardTitle>
        <CardDescription>{t("leaveDaysAuto")}</CardDescription>
        <BlankFormLink onDownload={() => leaveService.blankForm(locale)} />
      </CardHeader>
      <CardContent>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); mutation.mutate(); }}>
          <FormError message={error} />
          {ok && <p className="rounded-lg bg-emerald-500/10 p-3 text-sm text-emerald-400">{t("requestSubmitted")}</p>}
          <Field label={t("leaveType")} hint={selected?.requires_attachment ? t("attachmentRequiredHint") : undefined}>
            <Select required value={form.leave_type} onChange={(e) => setForm({ ...form, leave_type: e.target.value })}>
              <option value="">—</option>
              {types?.results.map((lt) => <option key={lt.id} value={lt.id}>{lt.name}</option>)}
            </Select>
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("from")}>
              <DateInput required value={form.start_date} onChange={(v) => setForm({ ...form, start_date: v })} />
            </Field>
            {!form.is_half_day && (
              <Field label={t("to")}>
                <DateInput required value={form.end_date} onChange={(v) => setForm({ ...form, end_date: v })} />
              </Field>
            )}
          </div>
          <Checkbox label={t("halfDay")} checked={form.is_half_day} onChange={(e) => setForm({ ...form, is_half_day: e.target.checked })} />
          <SubstitutePicker start={form.start_date} end={form.is_half_day ? form.start_date : form.end_date}
            value={form.substitute} onChange={(substitute) => setForm({ ...form, substitute })} required={selected?.requires_substitute} />
          <Field label={t("reason")}>
            <Textarea required value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
          </Field>
          <Field label={t("attachment")}>
            <Input type="file" accept="image/*,application/pdf" required={selected?.requires_attachment} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </Field>
          <Button type="submit" className="w-full" disabled={mutation.isPending}>
            <Send className="h-4 w-4 rtl:rotate-180" /> {t("submit")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function LeaveApprovals() {
  const t = useTranslations("App");
  const locale = useLocale();
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["leaves", "awaiting"],
    queryFn: () => leaveService.getRequests({ awaiting_my_approval: true, page_size: 100 }),
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["leaves"] });
  const [editing, setEditing] = useState<LeaveRequest | null>(null);

  if (isLoading) return <LoadingRows />;
  if (!data?.results.length) return <EmptyState message={t("nothingToApprove")} />;
  return (
    <div className="space-y-3">
      {editing && <LeaveDialog leave={editing} onClose={() => setEditing(null)} />}
      {data.results.map((r) => (
        <Card key={r.id}>
          <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-medium text-white">{r.employee_name} <span className="text-xs text-slate-500">{r.employee_code}</span></p>
              <p className="text-sm text-slate-300">{r.leave_type_name} · {num(r.total_days)} {t("days")} · {formatDate(r.start_date)} → {formatDate(r.end_date)}</p>
              <p className="mt-1 text-xs text-slate-500">{r.reason}</p>
              <EnteredBy r={r} />
              <SubstituteLine r={r} />
              <div className="mt-2"><StatusBadge status={r.status} /></div>
            </div>
            <div className="flex items-center gap-2">
              <PdfButton onDownload={() => leaveService.downloadForm(r, locale)} />
              {r.can_edit && (
                <Button size="sm" variant="ghost" onClick={() => setEditing(r)}><Pencil className="h-4 w-4" /> {t("edit")}</Button>
              )}
              <ReviewActions
                onApprove={(remarks) => leaveService.approveRequest(r.id, remarks)}
                onReject={(remarks) => leaveService.rejectRequest(r.id, remarks)}
                onDone={refresh}
              />
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function AllLeaves() {
  const t = useTranslations("App");
  const tStatus = useTranslations("Status");
  const locale = useLocale();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [range, setRange] = useState({ from_date: "", to_date: "" });
  const filters = { status, search, ...range };
  const [editing, setEditing] = useState<LeaveRequest | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["leaves", "all", page, filters],
    queryFn: () => leaveService.getRequests({
      page, page_size: PAGE_SIZE, status: status || undefined, search: search || undefined,
      from_date: range.from_date || undefined, to_date: range.to_date || undefined,
    }),
  });
  const columns: Column<LeaveRequest>[] = [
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
    { key: "type", header: t("leaveType"), render: (r) => r.leave_type_name },
    { key: "period", header: t("period"), render: (r) => `${formatDate(r.start_date)} → ${formatDate(r.end_date)}` },
    { key: "days", header: t("days"), render: (r) => num(r.total_days) },
    { key: "sub", header: t("substitute"), render: (r) => r.substitute ? <SubstituteLine r={r} className="mt-0" /> : "—" },
    { key: "status", header: t("status"), render: (r) => <StatusBadge status={r.status} /> },
    { key: "by", header: t("reviewedBy"), render: (r) => r.reviewed_by_name || r.manager_approved_by_name || "—" },
    {
      key: "actions",
      header: "",
      className: "w-20",
      render: (r) => (
        <div className="flex items-center gap-1">
          <PdfButton onDownload={() => leaveService.downloadForm(r, locale)} />
          <ChangeSubstituteButton r={r} admin />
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
      {editing && <LeaveDialog leave={editing} onClose={() => setEditing(null)} />}
      <CardHeader>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input placeholder={t("searchEmployee")} value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">{t("allStatuses")}</option>
            {["PENDING", "MANAGER_APPROVED", "APPROVED", "REJECTED", "CANCELLED"].map((s) => <option key={s} value={s}>{tStatus(s)}</option>)}
          </Select>
          <DateInput title={t("from")} value={range.from_date} onChange={(v) => { setRange({ ...range, from_date: v }); setPage(1); }} />
          <DateInput title={t("to")} value={range.to_date} onChange={(v) => { setRange({ ...range, to_date: v }); setPage(1); }} />
        </div>
        <div className="mt-3">
          <ExportButtons onExport={(output) => leaveService.exportReport(filters, output, locale)} />
        </div>
      </CardHeader>
      <CardContent>
        <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} isLoading={isLoading} />
      </CardContent>
    </Card>
  );
}

function EnteredBy({ r }: { r: LeaveRequest }) {
  const t = useTranslations("App");
  if (!r.entered_by_hr) return null;
  return <p className="mt-0.5 text-[11px] text-violet-300">{t("enteredBy", { name: r.created_by_name ?? "" })}</p>;
}

/** HR: file a leave for an employee, or edit an existing request. */
function LeaveDialog({ leave, onClose }: { leave?: LeaveRequest; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { can } = useAuth();
  const canApprove = can("leaves.requests.approve");
  const { data: types } = useQuery({ queryKey: ["leave-types"], queryFn: leaveService.getTypes });
  const [form, setForm] = useState({
    employee: leave?.employee ?? "",
    leave_type: leave?.leave_type ?? "",
    start_date: leave?.start_date ?? "",
    end_date: leave?.end_date ?? "",
    reason: leave?.reason ?? "",
    is_half_day: leave?.is_half_day ?? false,
    approve_now: canApprove,
    substitute: leave?.substitute ?? "",
  });
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const selected = types?.results.find((x) => x.id === form.leave_type);

  const save = useMutation({
    mutationFn: () => {
      const fields = {
        leave_type: form.leave_type,
        start_date: form.start_date,
        end_date: form.is_half_day ? form.start_date : form.end_date,
        reason: form.reason,
        is_half_day: form.is_half_day,
        substitute: form.substitute || null,
      };
      return leave
        ? leaveService.updateRequest(leave.id, fields, file)
        : leaveService.createRequest({ ...fields, employee: form.employee, approve_now: canApprove && form.approve_now }, file);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["leaves"] });
      qc.invalidateQueries({ queryKey: ["leave-balances"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent
        title={leave ? t("editLeave") : t("addLeaveForEmployee")}
        description={leave ? (leave.status === "APPROVED" ? t("editApprovedLeaveHint") : undefined) : t("addLeaveHint")}
      >
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("employee")}>
            {leave ? (
              <p className="rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-sm text-white">
                {leave.employee_name} <span className="text-xs text-slate-500">{leave.employee_code}</span>
              </p>
            ) : (
              <EmployeeSelect required value={form.employee} onChange={(employee) => setForm({ ...form, employee })} />
            )}
          </Field>
          <Field label={t("leaveType")} hint={selected?.requires_attachment ? t("attachmentRequiredHint") : undefined}>
            <Select required value={form.leave_type} onChange={(e) => setForm({ ...form, leave_type: e.target.value })}>
              <option value="">—</option>
              {types?.results.map((lt) => <option key={lt.id} value={lt.id}>{lt.name}</option>)}
            </Select>
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("from")}>
              <DateInput required value={form.start_date} onChange={(v) => setForm({ ...form, start_date: v })} />
            </Field>
            {!form.is_half_day && (
              <Field label={t("to")}>
                <DateInput required value={form.end_date} min={form.start_date || undefined} onChange={(v) => setForm({ ...form, end_date: v })} />
              </Field>
            )}
          </div>
          <Checkbox label={t("halfDay")} checked={form.is_half_day} onChange={(e) => setForm({ ...form, is_half_day: e.target.checked })} />
          <SubstitutePicker admin employee={leave?.employee ?? form.employee} start={form.start_date}
            end={form.is_half_day ? form.start_date : form.end_date} value={form.substitute}
            onChange={(substitute) => setForm({ ...form, substitute })} required={selected?.requires_substitute} />
          <Field label={t("reason")}>
            <Textarea required value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
          </Field>
          <Field label={t("attachment")}>
            <Input
              type="file"
              accept="image/*,application/pdf"
              required={selected?.requires_attachment && !leave?.attachment}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </Field>
          {!leave && canApprove && (
            <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
              <Checkbox label={t("approveNow")} checked={form.approve_now} onChange={(e) => setForm({ ...form, approve_now: e.target.checked })} />
              <p className="ms-6 mt-1 text-xs text-slate-500">{t("approveNowHint")}</p>
            </div>
          )}
          <Button type="submit" className="w-full" disabled={save.isPending}>
            {leave ? t("saveChanges") : t("add")}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Leave types: which need an attachment or an acting employee, and which are offered. */
function LeaveTypes() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["leave-types", "all"], queryFn: leaveService.getTypes });
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: Partial<LeaveType> }) => leaveService.updateType(id, patch),
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ["leave-types"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  if (isLoading) return <LoadingRows />;
  const flags: (keyof LeaveType & ("requires_substitute" | "requires_attachment" | "is_active"))[] = ["requires_substitute", "requires_attachment", "is_active"];
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("leaveTypes")}</CardTitle>
        <CardDescription>{t("leaveTypesHint")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <FormError message={error} />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-white/[0.06] text-start text-xs text-slate-500">
                <th className="py-2 text-start font-medium">{t("leaveType")}</th>
                <th className="py-2 text-start font-medium">{t("maxDaysPerYear")}</th>
                {flags.map((f) => <th key={f} className="px-2 py-2 text-center font-medium">{t(`lt_${f}`)}</th>)}
              </tr>
            </thead>
            <tbody>
              {data?.results.map((lt) => (
                <tr key={lt.id} className="border-b border-white/[0.04]">
                  <td className="py-2.5 text-white">{lt.name} <span className="text-xs text-slate-500">{lt.code}</span></td>
                  <td className="py-2.5 text-slate-300">{lt.max_days_per_year}</td>
                  {flags.map((f) => (
                    <td key={f} className="px-2 py-2.5 text-center">
                      <input type="checkbox" className="h-4 w-4 accent-violet-500" aria-label={`${t(`lt_${f}`)} · ${lt.name}`}
                        checked={Boolean(lt[f])} disabled={save.isPending}
                        onChange={(e) => save.mutate({ id: lt.id, patch: { [f]: e.target.checked } })} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}
