"use client";

import { useState } from "react";
import { StatCard } from "@/components/dashboard/stat-card";
import { DataTable } from "@/components/ui/data-table";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { RoleGuard } from "@/components/auth/role-guard";
import type { Employee, EmploymentStatus } from "@/types";
import type { ColumnDef } from "@tanstack/react-table";
import { Users, UserPlus, Building2, Briefcase } from "lucide-react";

const statusVariant: Record<EmploymentStatus, "success" | "warning" | "danger" | "info" | "neutral"> = {
  ACTIVE: "success", ON_LEAVE: "info", PROBATION: "warning",
  SUSPENDED: "danger", TERMINATED: "danger", RESIGNED: "neutral",
};

const columns: ColumnDef<Employee>[] = [
  {
    accessorKey: "employee_id",
    header: "ID",
    cell: ({ row }) => <span className="font-mono text-xs font-semibold text-violet-400">{row.getValue("employee_id")}</span>,
  },
  {
    accessorKey: "full_name",
    header: "Name",
    cell: ({ row }) => (
      <div className="flex items-center gap-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-violet-500/20 to-indigo-500/20 text-xs font-bold text-violet-300">
          {(row.getValue("full_name") as string)?.charAt(0)}
        </div>
        <div>
          <p className="font-medium text-white">{row.getValue("full_name")}</p>
          <p className="text-xs text-slate-500">{row.original.email}</p>
        </div>
      </div>
    ),
  },
  { accessorKey: "department_name", header: "Department" },
  { accessorKey: "designation_title", header: "Designation" },
  {
    accessorKey: "employment_status",
    header: "Status",
    cell: ({ row }) => {
      const s = row.getValue("employment_status") as EmploymentStatus;
      return <Badge variant={statusVariant[s]}>{s.replace("_", " ")}</Badge>;
    },
  },
  { accessorKey: "employment_type", header: "Type", cell: ({ row }) => <span className="text-slate-400">{(row.getValue("employment_type") as string).replace("_", " ")}</span> },
  { accessorKey: "date_of_joining", header: "Joined" },
];

const sampleEmployees: Employee[] = [
  { id: "1", user: "u1", employee_id: "EMP-0001", full_name: "Ahmed Hassan", email: "ahmed@company.com", role: "EMPLOYEE", department: "d1", department_name: "Engineering", designation: "ds1", designation_title: "Senior Developer", reports_to: null, reports_to_name: null, phone_number: "+201234567890", employment_status: "ACTIVE", employment_type: "FULL_TIME", date_of_joining: "2024-03-15", date_of_leaving: null, gender: "MALE", profile_picture: null },
  { id: "2", user: "u2", employee_id: "EMP-0002", full_name: "Sara Mohamed", email: "sara@company.com", role: "EMPLOYEE", department: "d2", department_name: "Marketing", designation: "ds2", designation_title: "Marketing Lead", reports_to: null, reports_to_name: null, phone_number: "+201234567891", employment_status: "ACTIVE", employment_type: "FULL_TIME", date_of_joining: "2024-06-01", date_of_leaving: null, gender: "FEMALE", profile_picture: null },
  { id: "3", user: "u3", employee_id: "EMP-0003", full_name: "Omar Khalil", email: "omar@company.com", role: "EMPLOYEE", department: "d1", department_name: "Engineering", designation: "ds3", designation_title: "Junior Developer", reports_to: null, reports_to_name: null, phone_number: "+201234567892", employment_status: "PROBATION", employment_type: "FULL_TIME", date_of_joining: "2026-04-01", date_of_leaving: null, gender: "MALE", profile_picture: null },
  { id: "4", user: "u4", employee_id: "EMP-0004", full_name: "Fatima Ali", email: "fatima@company.com", role: "DEPT_MANAGER", department: "d3", department_name: "Finance", designation: "ds4", designation_title: "Finance Manager", reports_to: null, reports_to_name: null, phone_number: "+201234567893", employment_status: "ACTIVE", employment_type: "FULL_TIME", date_of_joining: "2023-01-10", date_of_leaving: null, gender: "FEMALE", profile_picture: null },
  { id: "5", user: "u5", employee_id: "EMP-0005", full_name: "Youssef Nabil", email: "youssef@company.com", role: "EMPLOYEE", department: "d4", department_name: "Sales", designation: "ds5", designation_title: "Sales Rep", reports_to: null, reports_to_name: null, phone_number: "+201234567894", employment_status: "ON_LEAVE", employment_type: "FULL_TIME", date_of_joining: "2025-08-20", date_of_leaving: null, gender: "MALE", profile_picture: null },
  { id: "6", user: "u6", employee_id: "EMP-0006", full_name: "Nadia Fouad", email: "nadia@company.com", role: "EMPLOYEE", department: "d2", department_name: "Marketing", designation: "ds6", designation_title: "Content Writer", reports_to: null, reports_to_name: null, phone_number: "+201234567895", employment_status: "ACTIVE", employment_type: "CONTRACT", date_of_joining: "2025-11-01", date_of_leaving: null, gender: "FEMALE", profile_picture: null },
];

export default function EmployeesPage() {
  return (
    <RoleGuard allowedRoles={["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER"]}>
      <div className="space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white">Employees</h1>
            <p className="mt-1 text-sm text-slate-400">Manage your workforce</p>
          </div>
          <Button><UserPlus className="mr-2 h-4 w-4" />Add Employee</Button>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard title="Total Employees" value={248} icon={Users} color="violet" trend={{ value: 5.2, isPositive: true }} />
          <StatCard title="Active" value={215} icon={Briefcase} color="emerald" />
          <StatCard title="Departments" value={8} icon={Building2} color="sky" />
          <StatCard title="New This Month" value={12} icon={UserPlus} color="indigo" trend={{ value: 15, isPositive: true }} />
        </div>

        <Card>
          <CardHeader><CardTitle>Employee Directory</CardTitle></CardHeader>
          <CardContent>
            <DataTable columns={columns} data={sampleEmployees} searchPlaceholder="Search employees..." pageSize={10} />
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
