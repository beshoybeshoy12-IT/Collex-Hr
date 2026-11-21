"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Inbox, UserPlus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FormError } from "@/components/ui/form";
import apiClient from "@/services/api-client";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/utils";

export type SignupRequest = {
  id: string; first_name: string; last_name: string; full_name: string; phone_number: string; email: string;
  national_id: string; job_note: string; channel: "app" | "web"; status: string; created_at: string;
};

export const signupRequests = {
  pending: async (): Promise<SignupRequest[]> =>
    (await apiClient.get("/auth/signup-requests/", { params: { status: "PENDING", page_size: 100 } })).data.results,
  reject: async (id: string, note: string) => (await apiClient.post(`/auth/signup-requests/${id}/reject/`, { note })).data,
};

/** HR: people who asked for an account. Accept = add the employee from the request; or reject. */
export function SignupRequestsCard({ onAccept }: { onAccept: (r: SignupRequest) => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const { data } = useQuery({ queryKey: ["signup-requests"], queryFn: signupRequests.pending });
  const reject = useMutation({
    mutationFn: ({ id, note }: { id: string; note: string }) => signupRequests.reject(id, note),
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ["signup-requests"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  if (!data?.length) return null;
  return (
    <Card className="border-violet-500/20">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Inbox className="h-5 w-5 text-violet-400" /> {t("signupRequests")}
          <span className="rounded-full bg-violet-500/15 px-2 py-0.5 text-xs text-violet-200">{data.length}</span>
        </CardTitle>
        <CardDescription>{t("signupRequestsHint")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <FormError message={error} />
        {data.map((r) => (
          <div key={r.id} className="flex flex-col gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0 space-y-1">
              <p className="font-medium text-white">
                {r.full_name}
                <span className="ms-2 rounded-md bg-white/5 px-1.5 py-0.5 text-[11px] text-slate-400">{t(r.channel === "web" ? "signupFromWeb" : "signupFromApp")}</span>
              </p>
              <p className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
                <span dir="ltr">{r.phone_number}</span>
                {r.email && <span dir="ltr">{r.email}</span>}
                {r.national_id && <span dir="ltr">{r.national_id}</span>}
                <span>{formatDate(r.created_at)}</span>
              </p>
              {r.job_note && <p className="text-xs text-slate-300">{t("signupJobNote")}: {r.job_note}</p>}
            </div>
            <div className="flex shrink-0 gap-2">
              <Button size="sm" onClick={() => onAccept(r)}><UserPlus className="h-4 w-4" /> {t("signupAccept")}</Button>
              <Button size="sm" variant="outline" className="hover:text-red-400" disabled={reject.isPending} onClick={() => {
                const note = window.prompt(t("signupRejectReason", { name: r.full_name }));
                if (note !== null) reject.mutate({ id: r.id, note });
              }}>
                <X className="h-4 w-4" /> {t("signupReject")}
              </Button>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
