"use client";

import { StatCard } from "@/components/dashboard/stat-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { RoleGuard } from "@/components/auth/role-guard";
import type { ColumnDef } from "@tanstack/react-table";
import type { PayrollRun } from "@/types";
import { Wallet, DollarSign, TrendingUp, FileText, Play } from "lucide-react";

const statusVariant: Record<string, "success" | "warning" | "danger" | "info" | "neutral" | "default"> = {
  DRAFT: "neutral", PROCESSING: "warning", COMPLETED: "info",
  APPROVED: "success", PAID: "success", CANCELLED: "danger",
};

const columns: ColumnDef<PayrollRun>[] = [
  { accessorKey: "title", header: "Title", cell: ({ row }) => <span className="font-medium text-white">{row.getValue("title")}</span> },
  { accessorKey: "year", header: "Year" },
  { accessorKey: "month", header: "Month", cell: ({ row }) => <span>{new Date(0, (row.getValue("month") as number) - 1).toLocaleString("en", { month: "long" })}</span> },
  { accessorKey: "employee_count", header: "Employees" },
  { accessorKey: "total_net", header: "Net Total", cell: ({ row }) => <span className="font-mono text-emerald-400">${Number(row.getValue("total_net")).toLocaleString()}</span> },
  { accessorKey: "status", header: "Status", cell: ({ row }) => { const s = row.getValue("status") as string; return <Badge variant={statusVariant[s] || "neutral"}>{s}</Badge>; } },
];

const sampleRuns: PayrollRun[] = [
  { id: "1", title: "Payroll - 2026-04", year: 2026, month: 4, status: "PAID", total_gross: 520000, total_deductions: 95000, total_net: 425000, employee_count: 245, processed_by_name: "Admin" },
  { id: "2", title: "Payroll - 2026-03", year: 2026, month: 3, status: "PAID", total_gross: 515000, total_deductions: 93000, total_net: 422000, employee_count: 240, processed_by_name: "Admin" },
  { id: "3", title: "Payroll - 2026-05", year: 2026, month: 5, status: "DRAFT", total_gross: 0, total_deductions: 0, total_net: 0, employee_count: 0, processed_by_name: null },
];

export default function PayrollPage() {
  return (
    <RoleGuard allowedRoles={["SUPER_ADMIN", "HR_MANAGER"]}>
      <div className="space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white">Payroll</h1>
            <p className="mt-1 text-sm text-slate-400">Salary processing & payslip management</p>
          </div>
          <Button><Play className="mr-2 h-4 w-4" />Generate Payroll</Button>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard title="Monthly Payroll" value="$425K" icon={Wallet} color="violet" trend={{ value: 2.1, isPositive: true }} />
          <StatCard title="Avg. Salary" value="$1,735" icon={DollarSign} color="emerald" />
          <StatCard title="Total Deductions" value="$95K" icon={TrendingUp} color="amber" />
          <StatCard title="Payslips Generated" value={245} icon={FileText} color="sky" />
        </div>

        <Card>
          <CardHeader><CardTitle>Payroll Runs</CardTitle></CardHeader>
          <CardContent>
            <DataTable columns={columns} data={sampleRuns} searchPlaceholder="Search payroll runs..." pageSize={10} />
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
