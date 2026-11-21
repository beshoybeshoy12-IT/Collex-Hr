"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ArrowLeftRight, Ban, Check, Copy, RotateCcw, Search, Smartphone, SmartphoneNfc } from "lucide-react";
import { SectionHeader, StatusBadge } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { DeviceCodeDialog } from "@/components/users/activation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { FormError, Select } from "@/components/ui/form";
import { employeeService } from "@/services/employees";
import { orgService } from "@/services/org";
import { usersService } from "@/services/users";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { cleanParams } from "@/services/files";
import { formatDate } from "@/lib/utils";
import type { MobileDevice } from "@/types";

const PAGE_SIZE = 25;
const EMPTY = { search: "", status: "", department: "", platform: "", dateField: "registered", from: "", to: "" };

export function DevicesTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { can } = useAuth();
  const manage = can("users.devices.manage");
  const [f, setF] = useState(EMPTY);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [changing, setChanging] = useState<MobileDevice | null>(null);
  const set = (patch: Partial<typeof EMPTY>) => { setF((x) => ({ ...x, ...patch })); setPage(1); };
  // search as you type, without a request per key
  useEffect(() => {
    const id = setTimeout(() => set({ search }), 350);
    return () => clearTimeout(id);
  }, [search]);

  const { data: units } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const params = cleanParams({
    search: f.search, status: f.status, department: f.department, platform: f.platform,
    [`${f.dateField}_from`]: f.from, [`${f.dateField}_to`]: f.to, page, page_size: PAGE_SIZE,
  });
  const { data, isLoading } = useQuery({ queryKey: ["devices", params], queryFn: () => orgService.devices(params) });
  const refresh = () => {
    setError(null);
    qc.invalidateQueries({ queryKey: ["devices"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
    qc.invalidateQueries({ queryKey: ["employees"] });
  };
  const onError = (e: unknown) => setError(apiErrorMessage(e));
  const approve = useMutation({ mutationFn: orgService.approveDevice, onSuccess: refresh, onError });
  const replace = useMutation({ mutationFn: orgService.replaceDevice, onSuccess: refresh, onError });
  const block = useMutation({ mutationFn: orgService.blockDevice, onSuccess: refresh, onError });
  const allowMany = useMutation({
    mutationFn: ({ user, on }: { user: string; on: boolean }) => usersService.save({ id: user, multi_device: on }),
    onSuccess: refresh, onError,
  });
  const busy = approve.isPending || replace.isPending || block.isPending || allowMany.isPending;
  const filtered = Object.entries(f).some(([k, v]) => v !== EMPTY[k as keyof typeof EMPTY]);

  const columns: Column<MobileDevice>[] = [
    {
      key: "user", header: t("employee"),
      render: (d) => (
        <div>
          <p className="font-medium text-white">{d.user_name}</p>
          <p className="text-xs text-slate-500" dir="ltr">{d.employee_code ?? d.user_email}</p>
        </div>
      ),
    },
    { key: "unit", header: t("department"), render: (d) => d.department_name ?? "—" },
    ...(manage ? [{
      key: "many", header: t("multiDevice"),
      render: (d: MobileDevice) => (
        <label className="flex items-center gap-2 text-xs text-slate-400" title={t("multiDeviceHint")}>
          <input type="checkbox" className="h-4 w-4 accent-violet-500" checked={Boolean(d.multi_device)} disabled={busy}
            aria-label={`${t("multiDevice")} · ${d.user_name}`}
            onChange={(e) => allowMany.mutate({ user: d.user, on: e.target.checked })} />
          {d.multi_device ? t("multiDeviceOn") : t("multiDeviceOff")}
        </label>
      ),
    }] : []),
    {
      key: "device", header: t("device"),
      render: (d) => (
        <div className="flex items-center gap-2">
          <Smartphone className="h-4 w-4 shrink-0 text-slate-400" />
          <div>
            <p>{d.device_model || d.platform}</p>
            <p className="text-xs text-slate-500">{d.os_version} · v{d.app_version || "?"}</p>
          </div>
        </div>
      ),
    },
    { key: "registered", header: t("registered"), render: (d) => formatDate(d.created_at) },
    { key: "seen", header: t("lastSeen"), render: (d) => (d.last_seen_at ? formatDate(d.last_seen_at) : "—") },
    {
      key: "status", header: t("status"),
      render: (d) => (
        <div className="space-y-0.5">
          <StatusBadge status={d.status} />
          {d.status === "APPROVED" && d.approved_by_name && <p className="text-[11px] text-slate-500">{t("approvedByName", { name: d.approved_by_name })}</p>}
        </div>
      ),
    },
    ...(manage ? [{
      key: "actions", header: "",
      render: (d: MobileDevice) => (
        <div className="flex flex-wrap justify-end gap-2">
          {d.status !== "APPROVED" && (d.replaces?.length ? (
            <>
              <Button size="sm" disabled={busy} title={t("replacePhoneHint", { old: d.replaces.join("، ") })}
                onClick={() => window.confirm(t("replacePhoneConfirm", { name: d.user_name, old: d.replaces!.join("، "), model: d.device_model || d.platform })) && replace.mutate(d.id)}>
                <ArrowLeftRight className="h-3.5 w-3.5" /> {t("replacePhone")}
              </Button>
              {d.multi_device && (
                <Button size="sm" variant="outline" disabled={busy} title={t("addPhoneHint")} onClick={() => approve.mutate(d.id)}>
                  <Copy className="h-3.5 w-3.5" /> {t("addPhone")}
                </Button>
              )}
            </>
          ) : (
            <Button size="sm" disabled={busy} onClick={() => approve.mutate(d.id)}>
              {d.status === "BLOCKED" ? <RotateCcw className="h-3.5 w-3.5" /> : <Check className="h-3.5 w-3.5" />} {t(d.status === "BLOCKED" ? "reapprove" : "approve")}
            </Button>
          ))}
          {d.status === "APPROVED" && (
            <Button size="sm" variant="outline" disabled={busy} onClick={() => setChanging(d)}>
              <SmartphoneNfc className="h-3.5 w-3.5" /> {t("changePhone")}
            </Button>
          )}
          {d.status !== "BLOCKED" && (
            <Button size="sm" variant="outline" disabled={busy} className="hover:text-red-400" onClick={() => window.confirm(t("confirmBlockDevice")) && block.mutate(d.id)}>
              <Ban className="h-3.5 w-3.5" /> {t("block")}
            </Button>
          )}
        </div>
      ),
    }] : []),
  ];

  return (
    <div className="space-y-5">
      <SectionHeader icon={Smartphone} title={t("employeePhones")} description={t("devicesHelp")} />
      <div className="grid gap-3 rounded-2xl border border-white/[0.06] bg-white/[0.02] p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <Input className="ps-9" value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t("devicesSearch")} aria-label={t("devicesSearch")} />
        </div>
        <Select value={f.status} onChange={(e) => set({ status: e.target.value })} aria-label={t("status")}>
          <option value="">{t("allStatuses")}</option>
          <option value="PENDING">{t("pendingApproval")}</option>
          <option value="APPROVED">{t("approved")}</option>
          <option value="BLOCKED">{t("blocked")}</option>
        </Select>
        <Select value={f.department} onChange={(e) => set({ department: e.target.value })} aria-label={t("department")}>
          <option value="">{t("allDepartments")}</option>
          {units?.results.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
        </Select>
        <Select value={f.dateField} onChange={(e) => set({ dateField: e.target.value })} aria-label={t("devicesDateField")}>
          <option value="registered">{t("registered")}</option>
          <option value="seen">{t("lastSeen")}</option>
        </Select>
        <DateInput title={t("from")} value={f.from} onChange={(v) => set({ from: v })} />
        <DateInput title={t("to")} value={f.to} min={f.from || undefined} onChange={(v) => set({ to: v })} />
        <div className="flex items-center gap-2">
          <Select className="flex-1" value={f.platform} onChange={(e) => set({ platform: e.target.value })} aria-label={t("devicesPlatform")}>
            <option value="">{t("devicesAllPlatforms")}</option>
            <option value="ANDROID">Android</option>
            <option value="IOS">iOS</option>
          </Select>
          {filtered && (
            <Button variant="ghost" size="sm" onClick={() => { setSearch(""); setF(EMPTY); setPage(1); }}>{t("clearFilters")}</Button>
          )}
        </div>
      </div>
      <FormError message={error} />
      <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} isLoading={isLoading} />
      {changing && <DeviceCodeDialog onClose={() => { setChanging(null); refresh(); }} user={{ id: changing.user, full_name: changing.user_name, login: changing.employee_code ?? undefined }} />}
    </div>
  );
}
