"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { Clock, Pencil, Smartphone } from "lucide-react";
import { PageHeader, StatusBadge } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { PeriodExport } from "@/components/common/download-buttons";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, FormError, Select, Textarea } from "@/components/ui/form";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { attendanceService } from "@/services/attendance";
import { orgService } from "@/services/org";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate, formatTime, num } from "@/lib/utils";

/** YYYY-MM-DD in local time (toISOString would shift to UTC). */
const localDate = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
import type { AttendanceRecord, MobilePunch } from "@/types";
import { DateTimeInput } from "@/components/ui/time-input";

const PAGE_SIZE = 25;
const STATUSES = ["PRESENT", "LATE", "ABSENT", "HALF_DAY", "ON_LEAVE", "ON_MISSION", "HOLIDAY", "WEEKEND"];

function toLocalInput(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function AttendancePage() {
  const t = useTranslations("App");
  const locale = useLocale();
  const tStatus = useTranslations("Status");
  const { can } = useAuth();
  const oversees = can("attendance.records.view", "team.members.view");
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ from_date: "", to_date: "", status: "", search: "" });
  const [editing, setEditing] = useState<AttendanceRecord | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["attendance", page, filters],
    queryFn: () =>
      attendanceService.getRecords({
        page,
        page_size: PAGE_SIZE,
        from_date: filters.from_date || undefined,
        to_date: filters.to_date || undefined,
        status: filters.status || undefined,
        search: filters.search || undefined,
        ordering: "-date",
      }),
  });

  const setFilter = (key: keyof typeof filters, value: string) => {
    setFilters((f) => ({ ...f, [key]: value }));
    setPage(1);
  };


  const columns: Column<AttendanceRecord>[] = [
    {
      key: "employee",
      header: t("employee"),
      render: (r) => (
        <div>
          <p className="font-medium text-white">{r.employee_name}</p>
          <p className="text-xs text-slate-500">{r.employee_code} · {r.department_name}</p>
        </div>
      ),
    },
    { key: "date", header: t("date"), render: (r) => formatDate(r.date) },
    {
      key: "in",
      header: t("checkIn"),
      render: (r) => (
        <span className={r.first_check_in ? "text-emerald-400" : "text-slate-600"}>
          {formatTime(r.first_check_in)} {r.check_in_source === "MOBILE" && <Smartphone className="inline h-3 w-3" />}
        </span>
      ),
    },
    {
      key: "out",
      header: t("checkOut"),
      render: (r) => <span className={r.last_check_out ? "text-sky-400" : "text-slate-600"}>{formatTime(r.last_check_out)}</span>,
    },
    { key: "hours", header: t("workHours"), render: (r) => (num(r.total_work_hours) > 0 ? `${num(r.total_work_hours).toFixed(1)}h` : "—") },
    {
      key: "ot",
      header: t("overtime"),
      render: (r) => (num(r.overtime_hours) > 0 ? <span className="text-violet-400">+{num(r.overtime_hours).toFixed(1)}h</span> : "—"),
    },
    {
      key: "late",
      header: t("late"),
      render: (r) => (r.is_late_entry ? <span className="text-amber-400">+{r.late_entry_minutes}m</span> : "—"),
    },
    { key: "status", header: t("status"), render: (r) => <StatusBadge status={r.status} /> },
    ...(can("attendance.records.edit")
      ? [
          {
            key: "edit",
            header: "",
            render: (r: AttendanceRecord) => (
              <Button variant="ghost" size="icon" onClick={() => setEditing(r)} aria-label={t("edit")}>
                <Pencil className="h-4 w-4" />
              </Button>
            ),
          },
        ]
      : []),
  ];

  return (
    <div className="space-y-8">
      <PageHeader
        title={t("attendance")}
        subtitle={t("attendanceSubtitle")}
        icon={Clock}
      />
      {can("reports.analytics.view", "attendance.records.view", "team.members.view") && (
        <PeriodExport
          label={t("attendanceReport")}
          csv
          initialFrom={localDate(new Date(new Date().getFullYear(), new Date().getMonth(), 1))}
          initialTo={localDate(new Date())}
          onExport={(from, to, output) => orgService.attendanceReport(from, to, output, locale)}
        />
      )}

      <Tabs defaultValue="records">
        {oversees && (
          <TabsList className="mb-4 bg-slate-900/60">
            <TabsTrigger value="records">{t("attendanceRecords")}</TabsTrigger>
            <TabsTrigger value="punches">{t("mobilePunches")}</TabsTrigger>
          </TabsList>
        )}
        <TabsContent value="records">
          <Card>
            <CardHeader>
              <div className="grid gap-3 sm:grid-cols-4">
                <Input placeholder={t("searchEmployee")} value={filters.search} onChange={(e) => setFilter("search", e.target.value)} />
                <DateInput value={filters.from_date} onChange={(v) => setFilter("from_date", v)} aria-label={t("from")} />
                <DateInput value={filters.to_date} onChange={(v) => setFilter("to_date", v)} aria-label={t("to")} />
                <Select value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
                  <option value="">{t("allStatuses")}</option>
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>{tStatus(s)}</option>
                  ))}
                </Select>
              </div>
            </CardHeader>
            <CardContent>
              <PagedTable
                columns={columns}
                rows={data?.results ?? []}
                count={data?.count ?? 0}
                page={page}
                pageSize={PAGE_SIZE}
                onPageChange={setPage}
                isLoading={isLoading}
              />
            </CardContent>
          </Card>
        </TabsContent>
        {oversees && (
          <TabsContent value="punches">
            <MobilePunchesCard />
          </TabsContent>
        )}
      </Tabs>

      {editing && <EditAttendanceDialog record={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function MobilePunchesCard() {
  const t = useTranslations("App");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["mobile-punches", page, result],
    queryFn: () => orgService.mobilePunches({ page, page_size: PAGE_SIZE, result: result || undefined }),
  });
  const columns: Column<MobilePunch>[] = [
    { key: "emp", header: t("employee"), render: (p) => <span className="font-medium text-white">{p.employee_name}</span> },
    { key: "time", header: t("time"), render: (p) => `${formatDate(p.timestamp)} ${formatTime(p.timestamp)}` },
    { key: "type", header: t("type"), render: (p) => (p.punch_type === "CHECK_IN" ? t("checkIn") : t("checkOut")) },
    { key: "result", header: t("result"), render: (p) => <StatusBadge status={p.result} /> },
    { key: "where", header: t("location"), render: (p) => p.location_name ?? (p.distance_meters != null ? `${Math.round(p.distance_meters)} m` : "—") },
    { key: "why", header: t("reason"), render: (p) => <span className="text-xs text-slate-400">{p.rejection_message || "—"}</span> },
  ];
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-4">
          <CardTitle>{t("mobilePunches")}</CardTitle>
          <Select value={result} onChange={(e) => { setResult(e.target.value); setPage(1); }} className="w-44">
            <option value="">{t("all")}</option>
            <option value="ACCEPTED">{t("accepted")}</option>
            <option value="REJECTED">{t("rejected")}</option>
          </Select>
        </div>
      </CardHeader>
      <CardContent>
        <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} isLoading={isLoading} />
      </CardContent>
    </Card>
  );
}

function EditAttendanceDialog({ record, onClose }: { record: AttendanceRecord; onClose: () => void }) {
  const t = useTranslations("App");
  const tStatus = useTranslations("Status");
  const qc = useQueryClient();
  const [checkIn, setCheckIn] = useState(toLocalInput(record.first_check_in));
  const [checkOut, setCheckOut] = useState(toLocalInput(record.last_check_out));
  const [status, setStatus] = useState("");
  const [remarks, setRemarks] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      attendanceService.updateRecord(record.id, {
        first_check_in: checkIn ? new Date(checkIn).toISOString() : undefined,
        last_check_out: checkOut ? new Date(checkOut).toISOString() : undefined,
        status: (status || undefined) as AttendanceRecord["status"] | undefined,
        remarks: remarks || undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["attendance"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("editAttendance")} description={`${record.employee_name} · ${formatDate(record.date)}`}>
        <div className="space-y-4">
          <FormError message={error} />
          <Field label={t("checkIn")}>
            <DateTimeInput value={checkIn} onChange={setCheckIn} />
          </Field>
          <Field label={t("checkOut")}>
            <DateTimeInput value={checkOut} onChange={setCheckOut} />
          </Field>
          <Field label={t("overrideStatus")} hint={t("overrideStatusHint")}>
            <Select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">{t("automatic")}</option>
              {STATUSES.map((s) => <option key={s} value={s}>{tStatus(s)}</option>)}
            </Select>
          </Field>
          <Field label={t("remarks")}>
            <Textarea value={remarks} onChange={(e) => setRemarks(e.target.value)} />
          </Field>
          <Button className="w-full" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
            {t("save")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
