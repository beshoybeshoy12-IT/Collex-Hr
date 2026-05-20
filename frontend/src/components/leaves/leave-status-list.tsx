"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { leaveService } from "@/services/leaves";
import { Badge } from "@/components/ui/badge";
import { 
  Calendar, 
  Clock, 
  CheckCircle2, 
  XCircle, 
  AlertCircle,
  FileText
} from "lucide-react";

const statusConfig = {
  PENDING: {
    label: "Pending",
    variant: "warning" as const,
    icon: Clock,
  },
  MANAGER_APPROVED: {
    label: "Manager Approved",
    variant: "info" as const,
    icon: CheckCircle2,
  },
  APPROVED: {
    label: "Approved",
    variant: "success" as const,
    icon: CheckCircle2,
  },
  REJECTED: {
    label: "Rejected",
    variant: "danger" as const,
    icon: XCircle,
  },
  CANCELLED: {
    label: "Cancelled",
    variant: "neutral" as const,
    icon: AlertCircle,
  },
};

export function LeaveStatusList() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["leaves"],
    queryFn: () => leaveService.getRequests(),
  });

  const requests = data?.results || [];

  if (isLoading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-24 w-full animate-pulse rounded-xl bg-slate-800/50" />
        ))}
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-red-500/10 p-4 text-center text-sm text-red-400">
        Failed to load leave requests.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-white">My Leave Requests</h3>
      </div>

      {requests.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center">
          <p className="text-sm text-slate-500">No leave requests found.</p>
        </div>
      ) : (
        <div className="grid gap-4">
          {requests.map((request) => {
            const config = statusConfig[request.status as keyof typeof statusConfig];
            const StatusIcon = config.icon;

            return (
              <div 
                key={request.id}
                className="group relative overflow-hidden rounded-xl border border-white/[0.06] bg-slate-900/40 p-4 transition-all hover:bg-slate-900/60"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <div className={`mt-1 rounded-lg p-2 ${
                      request.status === 'APPROVED' ? 'bg-emerald-500/10 text-emerald-500' :
                      request.status === 'REJECTED' ? 'bg-red-500/10 text-red-500' :
                      'bg-violet-500/10 text-violet-500'
                    }`}>
                      <Calendar className="h-5 w-5" />
                    </div>
                    
                    <div>
                      <h4 className="font-medium text-white">{request.leave_type_name}</h4>
                      <p className="text-xs text-slate-500 mt-1">
                        {new Date(request.start_date).toLocaleDateString()} - {new Date(request.end_date).toLocaleDateString()}
                      </p>
                      <div className="mt-2 flex items-center gap-3 text-xs text-slate-400">
                        <span className="flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {request.total_days} Days
                        </span>
                        {request.reason && (
                          <span className="flex items-center gap-1 max-w-[200px] truncate">
                            <FileText className="h-3 w-3" />
                            {request.reason}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-col items-end gap-2">
                    <Badge variant={config.variant} className="flex items-center gap-1">
                      <StatusIcon className="h-3 w-3" />
                      {config.label}
                    </Badge>
                    {request.review_date && (
                      <span className="text-[10px] text-slate-600">
                        Reviewed {new Date(request.review_date).toLocaleDateString()}
                      </span>
                    )}
                  </div>
                </div>

                {request.review_remarks && (
                  <div className="mt-3 rounded-lg bg-slate-950/50 p-2 text-xs text-slate-400">
                    <span className="font-medium text-slate-300">Remarks: </span>
                    {request.review_remarks}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
