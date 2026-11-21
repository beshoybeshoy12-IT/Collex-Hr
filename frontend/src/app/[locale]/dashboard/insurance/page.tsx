"use client";

import { useTranslations } from "next-intl";
import { Landmark } from "lucide-react";
import { RoleGuard } from "@/components/auth/role-guard";
import { PageHeader } from "@/components/common/page";
import { StatutoryTab } from "@/components/payroll/statutory-tab";

/** Social insurance and income tax: the same figures for every employee (payroll uses them). */
export default function InsurancePage() {
  const t = useTranslations("App");
  return (
    <RoleGuard permissions={["payroll.statutory.manage"]}>
      <div className="space-y-6">
        <PageHeader title={t("insuranceAndTax")} subtitle={t("insuranceSubtitle")} icon={Landmark} />
        <StatutoryTab />
      </div>
    </RoleGuard>
  );
}
