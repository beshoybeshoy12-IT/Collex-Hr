"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { CheckCircle2, Clock, Download, RefreshCw, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { orgService } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";

interface SyncResult {
  total_devices: number;
  total_new_logs: number;
  details: { device: string; result: { success: boolean; message?: string; error?: string; new_logs?: number } }[];
}

export function SyncPanel() {
  const t = useTranslations("Biometrics");
  const tApp = useTranslations("App");
  const qc = useQueryClient();
  const { data: devices } = useQuery({ queryKey: ["biometric-devices"], queryFn: orgService.biometricDevices });
  const sync = useMutation<SyncResult, unknown>({
    mutationFn: orgService.syncAll,
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["biometric-devices"] });
      qc.invalidateQueries({ queryKey: ["attendance"] });
    },
  });
  const active = devices?.results.filter((d) => d.is_active).length ?? 0;
  const errors = devices?.results.filter((d) => d.status === "ERROR").length ?? 0;

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Download className="h-5 w-5 text-violet-400" /> {t("pullAttendance")}</CardTitle>
          <CardDescription>{t("pullDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex flex-col items-center justify-center rounded-2xl border border-white/[0.06] bg-slate-900/50 p-6 text-center">
            <RefreshCw className={`mb-4 h-10 w-10 text-violet-400 ${sync.isPending ? "animate-spin" : ""}`} />
            <Button onClick={() => sync.mutate()} disabled={sync.isPending || active === 0}>
              <Download className="h-4 w-4" /> {sync.isPending ? t("syncing") : t("syncAll")}
            </Button>
            {active === 0 && <p className="mt-3 text-xs text-slate-500">{t("noDevices")}</p>}
          </div>
          {sync.isError && <p className="text-sm text-red-400">{apiErrorMessage(sync.error)}</p>}
          {sync.data && (
            <div className="space-y-2">
              <p className="text-sm text-slate-300">{sync.data.total_new_logs} {tApp("newLogs")}</p>
              {sync.data.details.map((d) => (
                <div key={d.device} className="flex items-center gap-2 text-sm">
                  {d.result.success ? <CheckCircle2 className="h-4 w-4 text-emerald-400" /> : <XCircle className="h-4 w-4 text-red-400" />}
                  <span className="text-white">{d.device}</span>
                  <span className="text-slate-400">{d.result.message ?? d.result.error}</span>
                </div>
              ))}
            </div>
          )}
          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
              <p className="mb-1 text-[10px] uppercase tracking-widest text-slate-500">{t("devices")}</p>
              <p className="text-xl font-bold text-white">{active} <span className="ms-1 text-[10px] font-normal text-emerald-400">{t("active")}</span></p>
            </div>
            <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
              <p className="mb-1 text-[10px] uppercase tracking-widest text-slate-500">{t("error")}</p>
              <p className={`text-xl font-bold ${errors ? "text-red-400" : "text-emerald-400"}`}>{errors}</p>
            </div>
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="text-base">{tApp("howItWorks")}</CardTitle></CardHeader>
        <CardContent className="space-y-3 text-xs leading-relaxed text-slate-400">
          <p className="flex gap-2"><Clock className="h-4 w-4 shrink-0" /> {tApp("autoSyncEvery15")}</p>
          <p>{tApp("biometricIdHint")}</p>
          <p>{tApp("firewallHint")}</p>
        </CardContent>
      </Card>
    </div>
  );
}
