"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { payrollService } from "@/services/payroll";
import { Button } from "@/components/ui/button";
import { 
  Download, 
  FileText, 
  CreditCard, 
  Calendar,
  ChevronRight,
  Loader2
} from "lucide-react";
import { useTranslations } from "next-intl";

export function PayslipList() {
  const t = useTranslations("Payroll");
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["payslips"],
    queryFn: () => payrollService.getPayslips(),
  });

  const payslips = data?.results || [];

  const handleDownload = async (id: string, year: number, month: number) => {
    setDownloadingId(id);
    try {
      await payrollService.downloadPayslip(id, `payslip_${year}_${month}.pdf`);
    } catch (error) {
      console.error("Failed to download payslip:", error);
    } finally {
      setDownloadingId(null);
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-20 w-full animate-pulse rounded-xl bg-slate-800/50" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-white">{t("payslips")}</h3>
      </div>

      <div className="grid gap-3">
        {payslips.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center text-sm text-slate-500">
            No payslips available yet.
          </div>
        ) : (
          payslips.map((payslip) => (
            <div 
              key={payslip.id}
              className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-slate-900/40 p-4 transition-colors hover:bg-slate-900/60"
            >
              <div className="flex items-center gap-4">
                <div className="rounded-lg bg-emerald-500/10 p-2 text-emerald-500">
                  <CreditCard className="h-5 w-5" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-medium text-white">
                      {new Date(0, payslip.payroll_run_month - 1).toLocaleString('default', { month: 'long' })} {payslip.payroll_run_year}
                    </h4>
                  </div>
                  <div className="mt-1 flex items-center gap-3 text-xs text-slate-400">
                    <span className="flex items-center gap-1">
                      <Calendar className="h-3 w-3" />
                      {new Date(payslip.created_at || "").toLocaleDateString()}
                    </span>
                    <span className="font-semibold text-emerald-400">
                      AED {Number(payslip.net_salary).toLocaleString()}
                    </span>
                  </div>
                </div>
              </div>

              <Button
                variant="outline"
                size="sm"
                className="h-9 gap-2"
                onClick={() => handleDownload(payslip.id, payslip.payroll_run_year, payslip.payroll_run_month)}
                disabled={downloadingId === payslip.id}
              >
                {downloadingId === payslip.id ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Download className="h-4 w-4" />
                )}
                {t("download")}
              </Button>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
