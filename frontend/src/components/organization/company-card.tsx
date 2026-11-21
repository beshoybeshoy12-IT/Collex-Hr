"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Building2, ImageIcon, Trash2, Upload } from "lucide-react";
import { SectionHeader } from "@/components/common/page";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, FormError } from "@/components/ui/form";
import { orgService, type SystemSettings } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";

const LOGO_ACCEPT = "image/png,image/jpeg,image/webp";
const LOGO_MAX_MB = 2;

/** The organization's names (Arabic / English) and logo, printed on every report, form and letter. */
export function CompanyCard({ settings }: { settings: SystemSettings | undefined }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [names, setNames] = useState({ company_name_ar: "", company_name_en: "" });
  const [seen, setSeen] = useState<SystemSettings | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  // the saved names, once loaded
  if (settings && settings !== seen) {
    setSeen(settings);
    setNames({ company_name_ar: settings.company_name_ar ?? "", company_name_en: settings.company_name_en ?? "" });
  }

  const { data: logoUrl } = useQuery({
    queryKey: ["company-logo", settings?.updated_at],
    queryFn: orgService.companyLogoUrl,
    enabled: Boolean(settings?.has_logo),
  });
  useEffect(() => () => { if (logoUrl) URL.revokeObjectURL(logoUrl); }, [logoUrl]);

  const done = (next: SystemSettings) => {
    qc.setQueryData(["system-settings"], next);
    qc.invalidateQueries({ queryKey: ["branding"] });
    setError(null);
  };
  const saveNames = useMutation({
    mutationFn: () => orgService.updateSystemSettings(names),
    onSuccess: (next) => { done(next); setSaved(true); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const upload = useMutation({ mutationFn: orgService.uploadCompanyLogo, onSuccess: done, onError: (e) => setError(apiErrorMessage(e)) });
  const remove = useMutation({ mutationFn: orgService.deleteCompanyLogo, onSuccess: done, onError: (e) => setError(apiErrorMessage(e)) });

  const pick = (file: File | undefined) => {
    if (!file) return;
    if (!LOGO_ACCEPT.split(",").includes(file.type)) return setError(t("companyLogoType"));
    if (file.size > LOGO_MAX_MB * 1024 * 1024) return setError(t("companyLogoTooBig", { max: LOGO_MAX_MB }));
    upload.mutate(file);
  };
  const changed = settings && (names.company_name_ar !== (settings.company_name_ar ?? "") || names.company_name_en !== (settings.company_name_en ?? ""));

  return (
    <div className="space-y-4">
      <SectionHeader icon={Building2} title={t("companyDetails")} description={t("companyDetailsHelp")} />
      <Card className="max-w-3xl">
        <CardContent className="space-y-5 p-5">
          <FormError message={error} />
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); saveNames.mutate(); }}>
            <Field label={t("companyNameAr")}>
              <Input dir="rtl" value={names.company_name_ar} placeholder="شركة …" onChange={(e) => { setSaved(false); setNames({ ...names, company_name_ar: e.target.value }); }} />
            </Field>
            <Field label={t("companyNameEn")}>
              <Input dir="ltr" value={names.company_name_en} placeholder="… Company" onChange={(e) => { setSaved(false); setNames({ ...names, company_name_en: e.target.value }); }} />
            </Field>
            <div className="flex items-center gap-3 sm:col-span-2">
              <Button type="submit" disabled={!changed || saveNames.isPending}>{t("save")}</Button>
              {saved && !changed && <span className="text-xs text-emerald-400">{t("saved")}</span>}
            </div>
          </form>

          <div className="flex flex-wrap items-center gap-4 border-t border-white/[0.06] pt-5">
            <div className="flex h-20 w-40 items-center justify-center overflow-hidden rounded-lg border border-dashed border-white/15 bg-white p-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {settings?.has_logo && logoUrl ? <img src={logoUrl} alt={t("companyLogo")} className="max-h-full max-w-full object-contain" /> : <ImageIcon className="h-6 w-6 text-slate-400" />}
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium text-white">{t("companyLogo")}</p>
              <p className="text-xs text-slate-500">{t("companyLogoHint", { max: LOGO_MAX_MB })}</p>
              <div className="flex flex-wrap gap-2">
                <label className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-white/10 px-3 py-1.5 text-sm text-slate-200 hover:bg-white/[0.06] ${upload.isPending ? "pointer-events-none opacity-50" : ""}`}>
                  <Upload className="h-4 w-4" /> {t(settings?.has_logo ? "companyLogoReplace" : "companyLogoUpload")}
                  <input type="file" accept={LOGO_ACCEPT} className="hidden" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
                </label>
                {settings?.has_logo && (
                  <Button variant="ghost" size="sm" className="hover:text-red-400" disabled={remove.isPending}
                    onClick={() => window.confirm(t("companyLogoRemoveConfirm")) && remove.mutate()}>
                    <Trash2 className="h-4 w-4" /> {t("delete")}
                  </Button>
                )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
