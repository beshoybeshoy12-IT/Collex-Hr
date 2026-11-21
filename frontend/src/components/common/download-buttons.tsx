"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { FileDown, FileSpreadsheet, FileText, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiErrorMessage } from "@/lib/api-error";
import type { ExportOutput } from "@/services/files";

/** Runs a download, showing a spinner and the server's error if it fails. */
function useDownload() {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = async (key: string, fn: () => Promise<unknown>) => {
    setBusy(key);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setBusy(null);
    }
  };
  return { busy, error, run };
}

/** "Excel" + "PDF" (and optionally "CSV") buttons for a report. */
export function ExportButtons({
  onExport,
  csv = false,
  label,
}: {
  onExport: (output: ExportOutput) => Promise<unknown>;
  csv?: boolean;
  label?: string;
}) {
  const t = useTranslations("App");
  const { busy, error, run } = useDownload();
  return (
    <div className="flex flex-wrap items-center gap-2">
      {label !== "" && <span className="text-xs text-slate-500">{label ?? t("exportReport")}</span>}
      {csv && (
        <Button size="sm" variant="outline" disabled={!!busy} onClick={() => run("csv", () => onExport("csv"))}>
          {busy === "csv" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileDown className="h-3.5 w-3.5 text-sky-400" />} CSV
        </Button>
      )}
      <Button size="sm" variant="outline" disabled={!!busy} onClick={() => run("xlsx", () => onExport("xlsx"))}>
        {busy === "xlsx" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-400" />} Excel
      </Button>
      <Button size="sm" variant="outline" disabled={!!busy} onClick={() => run("pdf", () => onExport("pdf"))}>
        {busy === "pdf" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5 text-red-400" />} PDF
      </Button>
      {error && <span className="text-xs text-red-400">{error}</span>}
    </div>
  );
}

/** Small icon button that downloads a request's PDF form. */
export function PdfButton({ onDownload, label }: { onDownload: () => Promise<unknown>; label?: string }) {
  const t = useTranslations("App");
  const { busy, error, run } = useDownload();
  return (
    <Button
      size={label ? "sm" : "icon"}
      variant="ghost"
      className={label ? "text-xs" : "h-8 w-8"}
      title={error ?? t("downloadForm")}
      disabled={!!busy}
      onClick={() => run("pdf", onDownload)}
    >
      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileDown className={error ? "h-4 w-4 text-red-400" : "h-4 w-4"} />}
      {label}
    </Button>
  );
}

/** Text link for a blank paper form. */
export function BlankFormLink({ onDownload }: { onDownload: () => Promise<unknown> }) {
  const t = useTranslations("App");
  const { busy, error, run } = useDownload();
  return (
    <button
      type="button"
      disabled={!!busy}
      onClick={() => run("blank", onDownload)}
      className="inline-flex items-center gap-1 text-xs text-violet-400 hover:underline disabled:opacity-50"
    >
      {busy ? <Loader2 className="h-3 w-3 animate-spin" /> : <FileDown className="h-3 w-3" />}
      {error ?? t("blankForm")}
    </button>
  );
}

/**
 * Report over a period: label, from / to pickers, export buttons.
 * `kind` "date" for day ranges, "month" for month ranges (payroll).
 */
export function PeriodExport({
  label,
  kind = "date",
  initialFrom,
  initialTo,
  csv = false,
  onExport,
}: {
  label: string;
  kind?: "date" | "month";
  initialFrom: string;
  initialTo: string;
  csv?: boolean;
  onExport: (from: string, to: string, output: ExportOutput) => Promise<unknown>;
}) {
  const t = useTranslations("App");
  const [from, setFrom] = useState(initialFrom);
  const [to, setTo] = useState(initialTo);
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2">
      <span className="text-sm font-medium text-white">{label}</span>
      <span className="text-xs text-slate-500">{t("from")}</span>
      <Input type={kind} value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} className="h-8 w-40" />
      <span className="text-xs text-slate-500">{t("to")}</span>
      <Input type={kind} value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} className="h-8 w-40" />
      <ExportButtons csv={csv} label="" onExport={(output) => onExport(from, to, output)} />
    </div>
  );
}
