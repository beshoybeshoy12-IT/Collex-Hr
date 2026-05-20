"use client";

import { StatCard } from "@/components/dashboard/stat-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import type { ColumnDef } from "@tanstack/react-table";
import type { LeaveRequest } from "@/types";
import { CalendarDays, CalendarCheck, CalendarX, Plus } from "lucide-react";

const statusVariant: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = {
  PENDING: "warning", APPROVED: "success", REJECTED: "danger", CANCELLED: "neutral",
};

const columns: ColumnDef<LeaveRequest>[] = [
  { accessorKey: "employee_name", header: "Employee", cell: ({ row }) => <span className="font-medium text-white">{row.getValue("employee_name")}</span> },
  { accessorKey: "leave_type_name", header: "Type", cell: ({ row }) => <Badge variant="default">{row.getValue("leave_type_name")}</Badge> },
  { accessorKey: "start_date", header: "From" },
  { accessorKey: "end_date", header: "To" },
  { accessorKey: "total_days", header: "Days" },
  { accessorKey: "status", header: "Status", cell: ({ row }) => { const s = row.getValue("status") as string; return <Badge variant={statusVariant[s]}>{s}</Badge>; } },
  { accessorKey: "reviewed_by_name", header: "Reviewed By", cell: ({ row }) => <span className="text-slate-400">{row.getValue("reviewed_by_name") || "—"}</span> },
];

const sampleLeaves: LeaveRequest[] = [
  { id: "1", employee: "e1", employee_name: "Ahmed Hassan", leave_type: "lt1", leave_type_name: "Annual", start_date: "2026-05-15", end_date: "2026-05-20", total_days: 5, reason: "Family vacation", status: "PENDING", reviewed_by_name: null, review_date: null },
  { id: "2", employee: "e2", employee_name: "Sara Mohamed", leave_type: "lt2", leave_type_name: "Sick", start_date: "2026-05-08", end_date: "2026-05-09", total_days: 2, reason: "Medical", status: "APPROVED", reviewed_by_name: "HR Admin", review_date: "2026-05-07" },
  { id: "3", employee: "e3", employee_name: "Omar Khalil", leave_type: "lt1", leave_type_name: "Annual", start_date: "2026-05-25", end_date: "2026-05-30", total_days: 5, reason: "Travel", status: "PENDING", reviewed_by_name: null, review_date: null },
  { id: "4", employee: "e4", employee_name: "Fatima Ali", leave_type: "lt3", leave_type_name: "Personal", start_date: "2026-05-12", end_date: "2026-05-12", total_days: 1, reason: "Personal errand", status: "REJECTED", reviewed_by_name: "HR Admin", review_date: "2026-05-11" },
];

export default function LeavesPage() {
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Leave Management</h1>
          <p className="mt-1 text-sm text-slate-400">Track and manage leave requests</p>
        </div>
        <Button><Plus className="mr-2 h-4 w-4" />New Request</Button>
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Pending Requests" value={7} icon={CalendarDays} color="amber" />
        <StatCard title="Approved" value={42} subtitle="This month" icon={CalendarCheck} color="emerald" />
        <StatCard title="Rejected" value={3} icon={CalendarX} color="rose" />
        <StatCard title="On Leave Today" value={18} icon={CalendarDays} color="sky" />
      </div>

      <Card>
        <CardHeader><CardTitle>Leave Requests</CardTitle></CardHeader>
        <CardContent>
          <DataTable columns={columns} data={sampleLeaves} searchPlaceholder="Search leave requests..." pageSize={10} />
        </CardContent>
      </Card>
    </div>
  );
}
