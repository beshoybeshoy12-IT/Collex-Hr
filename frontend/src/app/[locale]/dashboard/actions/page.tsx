"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { Gavel, Plus } from "lucide-react";
import { RoleGuard } from "@/components/auth/role-guard";
import { PageHeader } from "@/components/common/page";
import { ExportButtons } from "@/components/common/download-buttons";
import { ACTION_GROUPS, ActionDialog, ActionsTable } from "@/components/employees/actions";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Select } from "@/components/ui/form";
import { actionService, type ActionFilters } from "@/services/actions";
import { employeeService } from "@/services/employees";
import { useAuth } from "@/hooks/use-auth";
import type { ActionType } from "@/types";

export default function ActionsPage() {
  const t = useTranslations("Actions");
  const tApp = useTranslations("App");
  const tStatus = useTranslations("Status");
  const locale = useLocale();
  const { can } = useAuth();
  const [creating, setCreating] = useState(false);
  const [search, setSearch] = useState("");
  const [type, setType] = useState<ActionType | "">("");
  const [status, setStatus] = useState("");
  const [department, setDepartment] = useState("");
  const [range, setRange] = useState({ from_date: "", to_date: "" });
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });

  const filters: ActionFilters = {
    search: search || undefined, action_type: type, status: status || undefined, department: department || undefined,
    from_date: range.from_date || undefined, to_date: range.to_date || undefined,
  };

  return (
    <RoleGuard permissions={["employees.actions.view", "team.members.view"]}>
      <div className="space-y-8">
        <PageHeader
          title={t("title")}
          subtitle={t("subtitle")}
          icon={Gavel}
          actions={can("employees.actions.manage") && (
            <Button onClick={() => setCreating(true)}><Plus className="h-4 w-4" /> {t("newAction")}</Button>
          )}
        />
        <Card>
          <CardHeader>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
              <Input className="lg:col-span-2" placeholder={t("search")} value={search} onChange={(e) => setSearch(e.target.value)} />
              <Select value={type} onChange={(e) => setType(e.target.value as ActionType | "")}>
                <option value="">{t("allTypes")}</option>
                {ACTION_GROUPS.map((g) => (
                  <optgroup key={g.key} label={t(g.key)}>
                    {g.types.map((x) => <option key={x} value={x}>{t(`types.${x}`)}</option>)}
                  </optgroup>
                ))}
              </Select>
              <Select value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">{tApp("allStatuses")}</option>
                {["OPEN", "CLOSED", "CANCELLED"].map((s) => <option key={s} value={s}>{tStatus(s)}</option>)}
              </Select>
              <Select value={department} onChange={(e) => setDepartment(e.target.value)}>
                <option value="">{tApp("allDepartments")}</option>
                {departments?.results.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>
              <div className="flex gap-2">
                <DateInput title={tApp("from")} value={range.from_date} onChange={(v) => setRange({ ...range, from_date: v })} />
                <DateInput title={tApp("to")} value={range.to_date} onChange={(v) => setRange({ ...range, to_date: v })} />
              </div>
            </div>
            <div className="mt-3">
              <ExportButtons onExport={(output) => actionService.exportReport(filters, output, locale)} />
            </div>
          </CardHeader>
          <CardContent>
            {/* remount on filter change → back to page 1 */}
            <ActionsTable key={JSON.stringify(filters)} filters={filters} />
          </CardContent>
        </Card>
        {creating && <ActionDialog onClose={() => setCreating(false)} />}
      </div>
    </RoleGuard>
  );
}
