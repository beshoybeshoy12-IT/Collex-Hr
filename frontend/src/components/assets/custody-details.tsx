"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { ArrowDownLeft, ArrowUpRight, CheckCircle2, Download, ExternalLink, FileText, Lock, Pencil, Undo2, Upload, UserPlus, Wallet, Warehouse } from "lucide-react";
import { apiErrorMessage } from "@/lib/api-error";
import { Badge } from "@/components/ui/badge";
import { PdfButton } from "@/components/common/download-buttons";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { orgService } from "@/services/org";
import { useAuth } from "@/hooks/use-auth";
import { cn, formatCurrency, formatDate } from "@/lib/utils";
import type { Asset, AssetAssignment, AssetCategory, CustodyStatus } from "@/types";
import { KIND_BADGE } from "./categories-tab";

const STATUS_VARIANT: Record<CustodyStatus, "success" | "info" | "warning" | "neutral"> = {
  AVAILABLE: "success", ASSIGNED: "info", IN_MAINTENANCE: "warning", RETIRED: "neutral", SETTLED: "neutral",
};

export function CustodyStatusBadge({ status }: { status: CustodyStatus }) {
  const t = useTranslations("App");
  return <Badge variant={STATUS_VARIANT[status]} className="whitespace-nowrap">{t(`cu_status_${status}`)}</Badge>;
}

export type CustodyAction = "edit" | "handover" | "return" | "settle" | "stock";

/** Everything about one custody: its details, every handover with dates, and the receipts. */
export function CustodyDetails({ assetId, onAction, onClose }: { assetId: string; onAction: (kind: CustodyAction, asset: Asset) => void; onClose: () => void }) {
  const t = useTranslations("App");
  const { can } = useAuth();
  const { data: asset } = useQuery({ queryKey: ["assets", "detail", assetId], queryFn: () => orgService.asset(assetId) });
  const { data: categories } = useQuery({ queryKey: ["asset-categories"], queryFn: orgService.assetCategories });
  const { data: history } = useQuery({
    queryKey: ["asset-history", assetId],
    queryFn: () => orgService.assignments({ asset: assetId, page_size: 100, ordering: "-assigned_date" }),
  });
  if (!asset) return null;
  const category: AssetCategory | undefined = categories?.results.find((c) => c.id === asset.category);
  const cash = asset.kind === "CASH";
  const specs = (category?.fields ?? []).filter((f) => asset.specs[f.key]);
  const rows = history?.results ?? [];

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-3xl" title={`${asset.asset_tag} · ${asset.name}`}>
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={KIND_BADGE[asset.kind]}>{t(`cu_kind_${asset.kind}`)}</Badge>
            <span className="text-sm text-slate-400">{asset.category_name}</span>
            <CustodyStatusBadge status={asset.status} />
            {asset.locked && <span className="inline-flex items-center gap-1 text-xs text-slate-500"><Lock className="h-3 w-3" /> {t("cu_lockedNote")}</span>}
            <div className="ms-auto flex flex-wrap gap-2">
              {!asset.locked && !cash && can("assets.items.edit") && <Button size="sm" variant="outline" onClick={() => onAction("edit", asset)}><Pencil className="h-3.5 w-3.5" /> {t("edit")}</Button>}
              {asset.holder && !cash && can("assets.custody.return") && <Button size="sm" variant="outline" onClick={() => onAction("return", asset)}><Undo2 className="h-3.5 w-3.5" /> {t("returnAsset")}</Button>}
              {asset.holder && cash && can("assets.cash.settle") && <Button size="sm" onClick={() => onAction("settle", asset)}><Wallet className="h-3.5 w-3.5" /> {t("cu_settle")}</Button>}
              {!asset.holder && !cash && can("assets.items.edit") && <Button size="sm" variant="outline" onClick={() => onAction("stock", asset)}><Warehouse className="h-3.5 w-3.5" /> {t("cu_moveInStore")}</Button>}
              {!asset.holder && !cash && asset.status === "AVAILABLE" && can("assets.custody.handover") && <Button size="sm" onClick={() => onAction("handover", asset)}><UserPlus className="h-3.5 w-3.5" /> {t("cu_handOver")}</Button>}
            </div>
          </div>

          <dl className="grid gap-x-6 gap-y-3 rounded-lg border border-white/[0.06] bg-white/[0.02] p-4 text-sm sm:grid-cols-3">
            <Info label={t("tag")} value={<span className="font-mono" dir="ltr">{asset.asset_tag}</span>} />
            {!cash && <Info label={t("serialNumber")} value={asset.serial_number ? <span dir="ltr">{asset.serial_number}</span> : "—"} />}
            {!cash && <Info label={t("cu_whereNow")} value={asset.holder
              ? t("cu_withHolder", { name: asset.holder.employee_name, date: formatDate(asset.holder.assigned_date) })
              : asset.store_name ?? "—"} />}
            <Info label={t(cash ? "cu_amountHanded" : "cost")} value={formatCurrency(asset.purchase_cost)} />
            {!cash && <Info label={t("cu_hrReceivedDate")} value={formatDate(asset.purchase_date)} />}
            {!cash && <Info label={t("condition")} value={t(`cu_cond_${asset.condition}`)} />}
            {specs.map((f) => <Info key={f.key} label={f.label} value={f.type === "date" ? formatDate(asset.specs[f.key]) : asset.specs[f.key]} />)}
            {asset.description && <div className="sm:col-span-3"><Info label={t("description")} value={asset.description} /></div>}
          </dl>

          <div className="space-y-2">
            <p className="text-sm font-medium text-white">{t(cash ? "cu_advanceRecord" : "cu_history")}</p>
            {!rows.length ? (
              <p className="rounded-lg border border-dashed border-white/10 py-6 text-center text-sm text-slate-500">{t("cu_noHistory")}</p>
            ) : (
              <ol className="space-y-3">{rows.map((a) => <Handover key={a.id} a={a} />)}</ol>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function Info({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 break-words text-slate-200">{value}</dd>
    </div>
  );
}

const STATE_VARIANT = { ACTIVE: "info", RETURNED: "success", SETTLED: "success" } as const;

/** One handover: given (date, amount / condition), then returned or settled, with its receipts. */
function Handover({ a }: { a: AssetAssignment }) {
  const t = useTranslations("App");
  const { can } = useAuth();
  const locale = useLocale();
  const balance = Number(a.balance ?? 0);
  const receipts = useMemo(() => a.attachments.filter((f) => f.kind === "RECEIPT"), [a.attachments]);
  return (
    <li className="space-y-3 rounded-lg border border-white/[0.06] bg-white/[0.02] p-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium text-white">{a.employee_name} <span className="text-xs font-normal text-slate-500">({a.employee_code})</span></p>
        <div className="flex items-center gap-2">
          <PdfButton label={t("cu_acknowledgment")} onDownload={() => orgService.custodyAcknowledgment(a.id, a.asset_tag, locale)} />
          <Badge variant={STATE_VARIANT[a.state]}>{t(`cu_state_${a.state}`)}</Badge>
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Step icon={ArrowUpRight} tone="text-sky-300" title={t("cu_handedOn", { date: formatDate(a.assigned_date) })}
          lines={[
            a.amount !== null ? `${t("cu_amountHanded")}: ${formatCurrency(a.amount)}` : "",
            a.handover_condition ? `${t("cu_conditionAtHandover")}: ${t(`cu_cond_${a.handover_condition}`)}` : "",
            a.assigned_by_name ? t("cu_by", { name: a.assigned_by_name }) : "",
            a.notes,
          ]} />
        {a.returned_date ? (
          <Step icon={ArrowDownLeft} tone="text-emerald-300"
            title={t(a.state === "SETTLED" ? "cu_settledOn" : "cu_returnedOn", { date: formatDate(a.returned_date) })}
            lines={[
              a.return_condition ? `${t("cu_conditionNow")}: ${t(`cu_cond_${a.return_condition}`)}` : "",
              a.return_store_name ? t("cu_backInto", { store: a.return_store_name }) : "",
              a.state === "SETTLED" ? `${t("cu_spent")}: ${formatCurrency(a.spent_amount ?? 0)} · ${t("cu_returnedCash")}: ${formatCurrency(a.returned_amount ?? 0)}` : "",
              a.closed_by_name ? t("cu_by", { name: a.closed_by_name }) : "",
              a.close_notes,
            ]} />
        ) : (
          <p className="self-center text-xs text-slate-500">{t("cu_stillWith")}</p>
        )}
      </div>
      {a.state === "SETTLED" && (
        <p className={cn("rounded-md px-3 py-2", balance > 0 ? "bg-red-500/10 text-red-300" : balance < 0 ? "bg-sky-500/10 text-sky-300" : "bg-emerald-500/10 text-emerald-300")}>
          {balance > 0 ? t("cu_balanceDue", { amount: formatCurrency(balance) }) : balance < 0 ? t("cu_balanceOwed", { amount: formatCurrency(-balance) }) : t("cu_balanceZero")}
          {a.shortage_resolution && <span> · {t(`cu_res_${a.shortage_resolution}`)}</span>}
          {a.shortage_installments && <span> · {t("cu_deductedFrom", { count: a.shortage_installments, start: a.shortage_start ?? "" })}</span>}
          {a.shortage_reason && <span className="block text-xs opacity-80">{t("cu_reason")}: {a.shortage_reason}</span>}
        </p>
      )}
      <SignedAcknowledgment a={a} canUpload={can(a.kind === "CASH" ? "assets.cash.issue" : "assets.custody.handover")} />
      {receipts.length > 0 && <Receipts assignmentId={a.id} files={receipts} title={t("cu_receipts")} />}
    </li>
  );
}

function Step({ icon: Icon, tone, title, lines }: { icon: typeof ArrowUpRight; tone: string; title: string; lines: string[] }) {
  return (
    <div className="flex gap-2">
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", tone)} />
      <div className="space-y-0.5">
        <p className="text-slate-200">{title}</p>
        {lines.filter(Boolean).map((l, i) => <p key={i} className="text-xs text-slate-400">{l}</p>)}
      </div>
    </div>
  );
}

const ACK_ACCEPT = "image/jpeg,image/png,image/webp,application/pdf";

/** The acknowledgment signed by the employee: upload it (photo or scanned PDF), view it, replace it. */
function SignedAcknowledgment({ a, canUpload }: { a: AssetAssignment; canUpload: boolean }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const signed = useMemo(() => a.attachments.filter((f) => f.kind === "SIGNED_ACK"), [a.attachments]);
  const upload = useMutation({
    mutationFn: (file: File) => orgService.uploadSignedAcknowledgment(a.id, file),
    onSuccess: () => { setError(null); for (const k of ["asset-history", "assets"]) qc.invalidateQueries({ queryKey: [k] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const pick = (file: File | undefined) => {
    if (!file) return;
    const pdf = file.type === "application/pdf";
    if (!ACK_ACCEPT.split(",").includes(file.type)) return setError(t("cu_fileType", { name: file.name }));
    if (file.size > (pdf ? 5 : 10) * 1024 * 1024) return setError(t("cu_fileTooBig", { name: file.name, max: pdf ? 5 : 10 }));
    upload.mutate(file);
  };
  return (
    <div className="space-y-2 rounded-md border border-white/[0.06] bg-white/[0.02] p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className={cn("flex items-center gap-1.5 text-xs font-medium", signed.length ? "text-emerald-300" : "text-amber-300")}>
          {signed.length ? <CheckCircle2 className="h-3.5 w-3.5" /> : <FileText className="h-3.5 w-3.5" />}
          {t(signed.length ? "cu_signedUploaded" : "cu_signedMissing")}
        </p>
        {canUpload && <label className={cn("inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-white/10 px-2.5 py-1 text-xs text-slate-200 hover:bg-white/[0.06]",
          upload.isPending && "pointer-events-none opacity-50")}>
          <Upload className="h-3.5 w-3.5" /> {t(signed.length ? "cu_replaceSigned" : "cu_uploadSigned")}
          <input type="file" accept={ACK_ACCEPT} className="hidden" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
        </label>}
      </div>
      {error && <p className="text-xs text-red-400">{error}</p>}
      {signed.length > 0 && <Receipts assignmentId={a.id} files={signed} title={t("cu_signedAck")} />}
    </div>
  );
}

/** Receipt thumbnails (photos) and PDF chips; a photo opens large, a PDF in a new tab. */
function Receipts({ assignmentId, files, title }: { assignmentId: string; files: AssetAssignment["attachments"]; title: string }) {
  const t = useTranslations("App");
  const [urls, setUrls] = useState<Record<string, string>>({});
  const [viewing, setViewing] = useState<{ url: string; name: string; id: string } | null>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const isPdf = (f: AssetAssignment["attachments"][number]) => f.content_type === "application/pdf";

  // a PDF is fetched only when clicked (download managers grab every PDF a page loads)
  const openPdf = async (f: AssetAssignment["attachments"][number]) => {
    const tab = window.open("", "_blank");
    setOpening(f.id);
    try {
      const url = await orgService.assetFileUrl(assignmentId, f.id);
      if (tab) tab.location.href = url;
      else window.open(url, "_blank", "noopener");
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch {
      tab?.close();
    } finally {
      setOpening(null);
    }
  };

  // photo thumbnails load with the page
  useEffect(() => {
    let alive = true;
    const made: string[] = [];
    Promise.all(files.filter((f) => !isPdf(f)).map(async (f) => [f.id, await orgService.assetFileUrl(assignmentId, f.id)] as const))
      .then((pairs) => {
        pairs.forEach(([, u]) => made.push(u));
        if (alive) setUrls(Object.fromEntries(pairs));
      })
      .catch(() => undefined);
    return () => {
      alive = false;
      made.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [assignmentId, files]);

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium text-slate-400">{title}</p>
      <div className="flex flex-wrap gap-2">
        {files.map((f) => {
          const url = urls[f.id];
          return isPdf(f) ? (
            <button key={f.id} type="button" disabled={opening === f.id} onClick={() => openPdf(f)}
              className="flex h-20 w-28 flex-col items-center justify-center gap-1 rounded-md border border-white/10 bg-white/[0.04] px-2 text-xs text-slate-300 hover:bg-white/10">
              <FileText className="h-6 w-6 text-red-300" />
              <span className="w-full truncate text-center">{f.name}</span>
            </button>
          ) : (
            <button key={f.id} type="button" disabled={!url} onClick={() => url && setViewing({ url, name: f.name, id: f.id })}
              className="h-20 w-28 overflow-hidden rounded-md border border-white/10 bg-white/[0.04] hover:opacity-90" title={f.name}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {url ? <img src={url} alt={f.name} className="h-full w-full object-cover" /> : <span className="text-xs text-slate-500">…</span>}
            </button>
          );
        })}
      </div>
      {viewing && (
        <Dialog open onOpenChange={(o) => !o && setViewing(null)}>
          <DialogContent className="max-w-4xl" title={viewing.name}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={viewing.url} alt={viewing.name} className="mx-auto max-h-[70vh] rounded-md object-contain" />
            <div className="flex justify-end gap-2 pt-3">
              <Button size="sm" variant="outline" onClick={() => window.open(viewing.url, "_blank", "noopener")}><ExternalLink className="h-3.5 w-3.5" /> {t("cu_openNewTab")}</Button>
              <Button size="sm" variant="outline" onClick={() => orgService.downloadAssetFile(assignmentId, viewing.id, viewing.name)}><Download className="h-3.5 w-3.5" /> {t("cu_download")}</Button>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
