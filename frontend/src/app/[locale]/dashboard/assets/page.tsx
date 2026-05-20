"use client";

import { StatCard } from "@/components/dashboard/stat-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { RoleGuard } from "@/components/auth/role-guard";
import type { ColumnDef } from "@tanstack/react-table";
import { Package, Plus, Monitor, Wrench } from "lucide-react";

interface AssetRow {
  id: string; asset_tag: string; name: string; category_name: string;
  status: string; condition: string; assigned_to: string | null;
}

const statusVariant: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = {
  AVAILABLE: "success", ASSIGNED: "info", IN_MAINTENANCE: "warning", RETIRED: "neutral",
};

const columns: ColumnDef<AssetRow>[] = [
  { accessorKey: "asset_tag", header: "Tag", cell: ({ row }) => <span className="font-mono text-xs font-semibold text-violet-400">{row.getValue("asset_tag")}</span> },
  { accessorKey: "name", header: "Asset", cell: ({ row }) => <span className="font-medium text-white">{row.getValue("name")}</span> },
  { accessorKey: "category_name", header: "Category" },
  { accessorKey: "status", header: "Status", cell: ({ row }) => { const s = row.getValue("status") as string; return <Badge variant={statusVariant[s] || "neutral"}>{s.replace("_", " ")}</Badge>; } },
  { accessorKey: "condition", header: "Condition" },
  { accessorKey: "assigned_to", header: "Assigned To", cell: ({ row }) => <span className="text-slate-400">{row.getValue("assigned_to") || "Unassigned"}</span> },
];

const sampleAssets: AssetRow[] = [
  { id: "1", asset_tag: "AST-001", name: "MacBook Pro 16\"", category_name: "Laptop", status: "ASSIGNED", condition: "GOOD", assigned_to: "Ahmed Hassan" },
  { id: "2", asset_tag: "AST-002", name: "Dell Monitor 27\"", category_name: "Monitor", status: "AVAILABLE", condition: "NEW", assigned_to: null },
  { id: "3", asset_tag: "AST-003", name: "iPhone 15 Pro", category_name: "Phone", status: "ASSIGNED", condition: "GOOD", assigned_to: "Sara Mohamed" },
  { id: "4", asset_tag: "AST-004", name: "Standing Desk", category_name: "Furniture", status: "IN_MAINTENANCE", condition: "FAIR", assigned_to: null },
  { id: "5", asset_tag: "AST-005", name: "ThinkPad X1 Carbon", category_name: "Laptop", status: "ASSIGNED", condition: "GOOD", assigned_to: "Omar Khalil" },
];

export default function AssetsPage() {
  return (
    <RoleGuard allowedRoles={["SUPER_ADMIN", "HR_MANAGER"]}>
      <div className="space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white">Asset Management</h1>
            <p className="mt-1 text-sm text-slate-400">Track company assets and assignments</p>
          </div>
          <Button><Plus className="mr-2 h-4 w-4" />Add Asset</Button>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard title="Total Assets" value={156} icon={Package} color="violet" />
          <StatCard title="Assigned" value={98} icon={Monitor} color="emerald" />
          <StatCard title="Available" value={45} icon={Package} color="sky" />
          <StatCard title="In Maintenance" value={13} icon={Wrench} color="amber" />
        </div>

        <Card>
          <CardHeader><CardTitle>Asset Inventory</CardTitle></CardHeader>
          <CardContent>
            <DataTable columns={columns} data={sampleAssets} searchPlaceholder="Search assets..." pageSize={10} />
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
