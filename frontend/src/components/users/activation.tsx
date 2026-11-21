"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Check, Copy, RefreshCw, Smartphone, SmartphoneNfc } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { FormError } from "@/components/ui/form";
import { usersService } from "@/services/users";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/utils";

/** The phone code, big, with what the employee does with it. */
export function DeviceCodeView({ login, code }: { login?: string; code: string }) {
  const t = useTranslations("App");
  const [copied, setCopied] = useState(false);
  const copy = () => {
    const text = `${login ? `${t("activationLogin")}: ${login}\n` : ""}${t("deviceCode")}: ${code}`;
    navigator.clipboard?.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 2000); }).catch(() => {});
  };
  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-violet-500/30 bg-violet-500/[0.06] p-4 text-center">
        <p className="text-xs text-slate-400">{t("deviceCode")}</p>
        <p dir="ltr" className="mt-1 select-all font-mono text-3xl font-bold tracking-[0.3em] text-white">{code}</p>
        {login && <p className="mt-2 text-sm text-slate-300">{t("activationLogin")}: <span dir="ltr" className="font-mono text-violet-300">{login}</span></p>}
        <p className="mt-1 text-xs text-slate-500">{t("deviceCodeValidity")}</p>
      </div>
      <ol className="list-inside list-decimal space-y-1 text-sm text-slate-300">
        <li>{t("deviceStep1")}</li>
        <li>{t("deviceStep2")}</li>
        <li>{t("deviceStep3")}</li>
      </ol>
      <Button type="button" variant="outline" className="w-full" onClick={copy}>
        {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />} {copied ? t("copied") : t("copyCode")}
      </Button>
    </div>
  );
}

/** HR: the code that binds the employee's phone (the open one, or a new one). */
export function DeviceCodeDialog({ user, onClose }: { user: { id: string; full_name: string; login?: string }; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const { data, isLoading, error: loadError } = useQuery({
    queryKey: ["device-code", user.id],
    queryFn: () => usersService.deviceCode(user.id),
    staleTime: 0,
  });
  const renew = useMutation({
    mutationFn: (action: "renew" | "change_phone") => usersService.deviceCode(user.id, action),
    onSuccess: (d) => { setError(null); qc.setQueryData(["device-code", user.id], d); qc.invalidateQueries({ queryKey: ["employees"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`${t(data && !data.code ? "changePhone" : "deviceCodeTitle")} · ${user.full_name}`} description={data && !data.code ? undefined : t("deviceCodeHint")}>
        <FormError message={error ?? (loadError ? apiErrorMessage(loadError) : null)} />
        {isLoading && <div className="h-40 animate-pulse rounded-xl bg-white/[0.03]" />}
        {data && (
          <div className="space-y-4">
            {data.bound_device && (
              <p className="flex items-center gap-2 rounded-lg bg-emerald-500/10 p-3 text-sm text-emerald-300">
                <Smartphone className="h-4 w-4 shrink-0" />
                {t("phoneBoundTo", { model: data.bound_device.model || "—", date: data.bound_device.approved_at ? formatDate(data.bound_device.approved_at) : "—" })}
              </p>
            )}
            {data.code ? (
              <>
                <DeviceCodeView login={user.login} code={data.code} />
                <Button type="button" variant="ghost" className="w-full text-xs" disabled={renew.isPending}
                  onClick={() => window.confirm(t("deviceCodeRenewConfirm")) && renew.mutate("renew")}>
                  <RefreshCw className="h-4 w-4" /> {t("deviceCodeRenew")}
                </Button>
              </>
            ) : (
              <>
                <p className="text-sm text-slate-400">{t("changePhoneHint")}</p>
                <Button type="button" className="w-full" disabled={renew.isPending}
                  onClick={() => window.confirm(t("changePhoneConfirm", { name: user.full_name })) && renew.mutate("change_phone")}>
                  <SmartphoneNfc className="h-4 w-4" /> {t("changePhone")}
                </Button>
              </>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
