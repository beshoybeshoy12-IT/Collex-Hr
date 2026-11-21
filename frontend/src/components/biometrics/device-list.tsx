"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Loader2, Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select } from "@/components/ui/form";
import { EmptyState, LoadingRows, StatusBadge } from "@/components/common/page";
import { orgService } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate, formatTime } from "@/lib/utils";
import type { BiometricDevice } from "@/types";

export function DeviceList() {
  const t = useTranslations("Biometrics");
  const tApp = useTranslations("App");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Partial<BiometricDevice> | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["biometric-devices"], queryFn: orgService.biometricDevices });

  const sync = useMutation({
    mutationFn: orgService.syncDevice,
    onSuccess: (res) => setMessage(res.message ?? null),
    onError: (e) => setMessage(apiErrorMessage(e)),
    onSettled: () => qc.invalidateQueries({ queryKey: ["biometric-devices"] }),
  });
  const remove = useMutation({ mutationFn: orgService.deleteBiometricDevice, onSuccess: () => qc.invalidateQueries({ queryKey: ["biometric-devices"] }) });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">{t("devices")}</h2>
          <p className="text-sm text-slate-400">{tApp("biometricHelp")}</p>
        </div>
        <Button onClick={() => setEditing({ port: 4370, is_active: true, punch_mode: "FIRST_LAST" })}>
          <Plus className="h-4 w-4" /> {t("addDevice")}
        </Button>
      </div>
      {message && <p className="rounded-lg bg-white/5 p-3 text-sm text-slate-300">{message}</p>}

      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("noDevices")} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data.results.map((device) => (
            <Card key={device.id}>
              <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
                <div className="space-y-1">
                  <CardTitle className="text-base">{device.name}</CardTitle>
                  <CardDescription className="text-xs">{device.ip_address}:{device.port}</CardDescription>
                </div>
                <StatusBadge status={device.status} />
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex justify-between"><span className="text-slate-500">{t("location")}</span><span className="text-slate-300">{device.location || "—"}</span></div>
                <div className="flex justify-between">
                  <span className="text-slate-500">{t("lastSync")}</span>
                  <span className="text-slate-300">{device.last_sync_time ? `${formatDate(device.last_sync_time)} ${formatTime(device.last_sync_time)}` : "—"}</span>
                </div>
                {device.last_error && <p className="rounded bg-red-500/10 p-2 text-red-300">{device.last_error}</p>}
                <div className="flex gap-2 pt-2">
                  <Button size="sm" className="flex-1" onClick={() => sync.mutate(device.id)} disabled={sync.isPending}>
                    {sync.isPending && sync.variables === device.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />} {t("syncNow")}
                  </Button>
                  <Button size="icon" variant="outline" onClick={() => setEditing(device)} aria-label={t("editDevice")}><Pencil className="h-3.5 w-3.5" /></Button>
                  <Button size="icon" variant="outline" className="hover:text-red-400" aria-label={tApp("delete")} onClick={() => window.confirm(tApp("confirmDelete")) && remove.mutate(device.id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {editing && <DeviceDialog value={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function DeviceDialog({ value, onClose }: { value: Partial<BiometricDevice>; onClose: () => void }) {
  const t = useTranslations("Biometrics");
  const tApp = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState<Partial<BiometricDevice> & { password?: number }>(value);
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => orgService.saveBiometricDevice(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["biometric-devices"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={form.id ? t("editDevice") : t("addDevice")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("deviceName")}><Input required value={form.name ?? ""} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <div className="grid grid-cols-3 gap-4">
            <Field label={t("ipAddress")} className="col-span-2"><Input required value={form.ip_address ?? ""} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} /></Field>
            <Field label={t("port")}><Input type="number" required value={form.port ?? 4370} onChange={(e) => setForm({ ...form, port: Number(e.target.value) })} /></Field>
          </div>
          <Field label={t("location")}><Input value={form.location ?? ""} onChange={(e) => setForm({ ...form, location: e.target.value })} /></Field>
          <Field label={tApp("commKey")}><Input type="number" value={form.password ?? 0} onChange={(e) => setForm({ ...form, password: Number(e.target.value) })} /></Field>
          <Field label={tApp("punchMode")} hint={tApp("punchModeHint")}>
            <Select value={form.punch_mode} onChange={(e) => setForm({ ...form, punch_mode: e.target.value as BiometricDevice["punch_mode"] })}>
              <option value="FIRST_LAST">{tApp("punchFirstLast")}</option>
              <option value="STATE">{tApp("punchState")}</option>
            </Select>
          </Field>
          <Checkbox label={t("active")} checked={Boolean(form.is_active)} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          <Button type="submit" className="w-full" disabled={save.isPending}>{tApp("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
