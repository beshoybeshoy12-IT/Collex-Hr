"use client";

import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { leaveService } from "@/services/leaves";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { 
  Calendar as CalendarIcon, 
  FileText, 
  Send,
  Loader2,
  AlertCircle
} from "lucide-react";
import { useTranslations } from "next-intl";

const leaveSchema = z.object({
  leave_type: z.string().min(1, "Leave type is required"),
  start_date: z.string().min(1, "Start date is required"),
  end_date: z.string().min(1, "End date is required"),
  reason: z.string().min(10, "Reason must be at least 10 characters"),
  total_days: z.number().min(0.5, "Total days must be at least 0.5"),
});

type LeaveFormValues = z.infer<typeof leaveSchema>;

export function LeaveRequestForm({ leaveTypes }: { leaveTypes: any[] }) {
  const t = useTranslations("Leaves");
  const tCommon = useTranslations("Common");
  const [error, setError] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<LeaveFormValues>({
    resolver: zodResolver(leaveSchema),
  });

  const mutation = useMutation({
    mutationFn: (data: LeaveFormValues) => leaveService.createRequest(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["leaves"] });
      reset();
      setError(null);
    },
    onError: (err: any) => {
      setError(err.response?.data?.error || "Failed to submit request. Please check your balance.");
    },
  });

  const onSubmit = (data: LeaveFormValues) => {
    mutation.mutate(data);
  };

  return (
    <div className="rounded-2xl border border-white/[0.06] bg-slate-900/50 p-6 backdrop-blur-xl">
      <div className="mb-6 flex items-center gap-3">
        <div className="rounded-lg bg-violet-500/10 p-2 text-violet-500">
          <CalendarIcon className="h-5 w-5" />
        </div>
        <div>
          <h3 className="text-lg font-semibold text-white">{t("requestLeave")}</h3>
          <p className="text-sm text-slate-400">Submit a new leave application</p>
        </div>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        {error && (
          <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-400">
            <AlertCircle className="h-4 w-4" />
            {error}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">{t("leaveType")}</label>
            <select
              {...register("leave_type")}
              className="w-full rounded-lg border border-slate-700 bg-slate-800/50 px-3 py-2 text-sm text-white focus:border-violet-500 focus:outline-none"
            >
              <option value="">{t("selectType")}</option>
              {leaveTypes.map((type) => (
                <option key={type.id} value={type.id}>{type.name}</option>
              ))}
            </select>
            {errors.leave_type && <p className="text-xs text-red-400">{errors.leave_type.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Total Days</label>
            <Input 
              {...register("total_days", { valueAsNumber: true })} 
              type="number" 
              step="0.5" 
              placeholder="e.g. 2" 
            />
            {errors.total_days && <p className="text-xs text-red-400">{errors.total_days.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">{t("startDate")}</label>
            <Input {...register("start_date")} type="date" />
            {errors.start_date && <p className="text-xs text-red-400">{errors.start_date.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">{t("endDate")}</label>
            <Input {...register("end_date")} type="date" />
            {errors.end_date && <p className="text-xs text-red-400">{errors.end_date.message}</p>}
          </div>
        </div>

        <div className="space-y-2">
          <label className="text-sm font-medium text-slate-300">{t("reason")}</label>
          <textarea
            {...register("reason")}
            rows={3}
            className="w-full rounded-lg border border-slate-700 bg-slate-800/50 px-3 py-2 text-sm text-white focus:border-violet-500 focus:outline-none"
            placeholder="Describe the reason for your leave..."
          />
          {errors.reason && <p className="text-xs text-red-400">{errors.reason.message}</p>}
        </div>

        <Button 
          type="submit" 
          className="w-full" 
          disabled={mutation.isPending}
        >
          {mutation.isPending ? (
            <>
              <Loader2 className="me-2 h-4 w-4 animate-spin" />
              ...
            </>
          ) : (
            <>
              <Send className="me-2 h-4 w-4 rtl:rotate-180" />
              {tCommon("submit")}
            </>
          )}
        </Button>
      </form>
    </div>
  );
}
