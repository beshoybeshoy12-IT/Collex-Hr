"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Check, UserCheck, UserRoundCog, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, FormError, Select } from "@/components/ui/form";
import { leaveService } from "@/services/leaves";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, formatDate, num } from "@/lib/utils";
import type { LeaveRequest } from "@/types";

/** Who covers the work during a leave (القائم بالعمل): colleagues of the unit (HR: anyone), busy ones disabled. */
export function SubstitutePicker({ employee, start, end, value, onChange, required, admin }: {
  employee?: string; start: string; end: string; value: string; onChange: (v: string) => void; required?: boolean; admin?: boolean;
}) {
  const t = useTranslations("App");
  const ready = Boolean(start) && (!admin || Boolean(employee));
  const { data: people, isFetching } = useQuery({
    queryKey: ["leave-substitutes", employee, start, end],
    queryFn: () => leaveService.substitutes({ employee, start_date: start, end_date: end || start }),
    enabled: ready,
  });
  const same = (people ?? []).filter((p) => p.same_unit || p.is_manager);
  const others = (people ?? []).filter((p) => !p.same_unit && !p.is_manager);
  const option = (p: NonNullable<typeof people>[number]) => (
    <option key={p.id} value={p.id} disabled={Boolean(p.busy) && p.id !== value}>
      {p.full_name} · {p.employee_code}{p.designation_title ? ` — ${p.designation_title}` : ""}
      {p.is_manager ? ` (${t("substituteManager")})` : ""}{p.busy ? ` — ${t(`substituteBusy_${p.busy}`)}` : ""}
    </option>
  );
  return (
    <Field label={t("substitute")} info={t("substituteInfo")}
      hint={!ready ? t("substitutePickDatesFirst") : people && !people.length ? t("substituteNone") : admin ? t("substituteAdminHint") : t("substituteHint")}>
      <Select required={required} disabled={!ready || isFetching} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{required ? "—" : t("substituteNoOne")}</option>
        {others.length ? (
          <>
            <optgroup label={t("substituteSameUnit")}>{same.map(option)}</optgroup>
            <optgroup label={t("substituteOtherUnits")}>{others.map(option)}</optgroup>
          </>
        ) : same.map(option)}
      </Select>
    </Field>
  );
}

const TONE: Record<string, string> = {
  PENDING: "bg-amber-500/10 text-amber-300",
  ACCEPTED: "bg-emerald-500/10 text-emerald-300",
  DECLINED: "bg-red-500/10 text-red-300",
};

/** "Acting employee: X (accepted)" under a request. */
export function SubstituteLine({ r, className }: { r: LeaveRequest; className?: string }) {
  const t = useTranslations("App");
  if (!r.substitute) return null;
  return (
    <div className={cn("mt-1 flex flex-wrap items-center gap-1.5 text-xs", className)}>
      <UserCheck className="h-3.5 w-3.5 text-slate-500" />
      <span className="text-slate-400">{t("substitute")}:</span>
      <span className="text-slate-200">{r.substitute_name}</span>
      {r.substitute_status && <span className={cn("rounded-md px-1.5 py-0.5 text-[11px]", TONE[r.substitute_status])}>{t(`substituteStatus_${r.substitute_status}`)}</span>}
      {r.substitute_status === "DECLINED" && r.substitute_note && <span className="text-slate-500">“{r.substitute_note}”</span>}
    </div>
  );
}

/** Name another acting employee for a request (the employee after a decline, or HR). */
export function ChangeSubstituteButton({ r, admin }: { r: LeaveRequest; admin?: boolean }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState(r.substitute ?? "");
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => leaveService.setSubstitute(r.id, value || null),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["leaves"] }); setOpen(false); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  if (!r.can_change_substitute) return null;
  return (
    <>
      <Button size="sm" variant="ghost" className={cn("text-xs", r.substitute_status === "DECLINED" && "text-amber-300")} onClick={() => setOpen(true)}>
        <UserRoundCog className="h-4 w-4" /> {t(r.substitute ? "changeSubstitute" : "addSubstitute")}
      </Button>
      {open && (
        <Dialog open onOpenChange={(o) => !o && setOpen(false)}>
          <DialogContent title={t(r.substitute ? "changeSubstitute" : "addSubstitute")}
            description={`${r.employee_name} · ${r.leave_type_name} · ${formatDate(r.start_date)} → ${formatDate(r.end_date)}`}>
            <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); save.mutate(); }}>
              <FormError message={error} />
              <SubstitutePicker admin={admin} employee={admin ? r.employee : undefined} start={r.start_date} end={r.end_date}
                value={value} onChange={setValue} required={r.requires_substitute} />
              <Button type="submit" className="w-full" disabled={save.isPending}>{t("saveChanges")}</Button>
            </form>
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}

/** Requests in which I am asked to act for a colleague, and the leaves I'm covering now. */
export function CoveringCard() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["leaves", "covering"], queryFn: leaveService.covering });
  const [error, setError] = useState<string | null>(null);
  const answer = useMutation({
    mutationFn: ({ id, accept, note }: { id: string; accept: boolean; note?: string }) => leaveService.answerSubstitute(id, accept, note),
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ["leaves"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  if (!data?.length) return null;
  const today = new Date().toISOString().slice(0, 10);
  return (
    <Card className="border-violet-500/20">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UserCheck className="h-5 w-5 text-violet-400" /> {t("coveringTitle")}</CardTitle>
        <CardDescription>{t("coveringHint")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <FormError message={error} />
        {data.map((r) => {
          const now = r.status === "APPROVED" && r.substitute_status === "ACCEPTED" && r.start_date <= today && today <= r.end_date;
          return (
            <div key={r.id} className={cn("flex flex-col gap-3 rounded-xl border p-4 sm:flex-row sm:items-center sm:justify-between",
              now ? "border-violet-500/30 bg-violet-500/[0.06]" : "border-white/[0.06] bg-white/[0.02]")}>
              <div>
                <p className="font-medium text-white">{r.employee_name} <span className="text-xs text-slate-500">{r.employee_code}</span></p>
                <p className="text-sm text-slate-300">{r.leave_type_name} · {num(r.total_days)} {t("days")} · {formatDate(r.start_date)} → {formatDate(r.end_date)}</p>
                <p className="mt-1 text-xs text-slate-400">
                  {now ? t("actingNow") : r.can_respond ? t("coveringAsked") : r.status === "APPROVED" ? t("actingUpcoming") : t("coveringAccepted")}
                </p>
              </div>
              {r.can_respond && (
                <div className="flex gap-2">
                  <Button size="sm" disabled={answer.isPending} onClick={() => answer.mutate({ id: r.id, accept: true })}>
                    <Check className="h-4 w-4" /> {t("acceptActing")}
                  </Button>
                  <Button size="sm" variant="outline" disabled={answer.isPending} onClick={() => {
                    const note = window.prompt(t("declineActingReason"));
                    if (note !== null) answer.mutate({ id: r.id, accept: false, note });
                  }}>
                    <X className="h-4 w-4" /> {t("declineActing")}
                  </Button>
                </div>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
