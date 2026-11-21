"use client";

import { useTranslations } from "next-intl";
import { LayoutDashboard } from "lucide-react";
import { PageHeader } from "@/components/common/page";
import { EmployeeDashboard } from "@/components/dashboard/employee-dashboard";
import { ManagerDashboard } from "@/components/dashboard/manager-dashboard";
import { useAuth } from "@/hooks/use-auth";

export default function DashboardPage() {
  const t = useTranslations("Dashboard");
  const { user, can, isLoading } = useAuth();

  return (
    <div className="space-y-8">
      <PageHeader
        title={t("title")}
        subtitle={user ? `${t("welcome")} — ${user.first_name}` : t("welcome")}
        icon={LayoutDashboard}
      />
      {isLoading || !user ? null : can("reports.analytics.view", "team.members.view") ? <ManagerDashboard /> : <EmployeeDashboard />}
    </div>
  );
}
