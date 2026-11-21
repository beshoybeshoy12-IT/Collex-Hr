"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Check, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiErrorMessage } from "@/lib/api-error";

/** Approve / reject buttons with an optional remark; reports API errors inline. */
export function ReviewActions({
  onApprove,
  onReject,
  onDone,
}: {
  onApprove: (remarks: string) => Promise<unknown>;
  onReject: (remarks: string) => Promise<unknown>;
  onDone: () => void;
}) {
  const t = useTranslations("App");
  const [error, setError] = useState<string | null>(null);
  const run = useMutation({
    mutationFn: async (kind: "approve" | "reject") => {
      const remarks = window.prompt(kind === "approve" ? t("approveRemarks") : t("rejectRemarks")) ?? null;
      if (remarks === null) return null; // dialog cancelled
      return kind === "approve" ? onApprove(remarks) : onReject(remarks);
    },
    onSuccess: (res) => res !== null && onDone(),
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <div className="flex flex-col items-end gap-1">
      <div className="flex gap-2">
        <Button size="sm" onClick={() => run.mutate("approve")} disabled={run.isPending}>
          <Check className="h-3.5 w-3.5" /> {t("approve")}
        </Button>
        <Button size="sm" variant="outline" className="hover:text-red-400" onClick={() => run.mutate("reject")} disabled={run.isPending}>
          <X className="h-3.5 w-3.5" /> {t("reject")}
        </Button>
      </div>
      {error && <span className="max-w-xs text-end text-xs text-red-400">{error}</span>}
    </div>
  );
}
