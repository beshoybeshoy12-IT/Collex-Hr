"use client";

import { useTranslations } from "next-intl";
import { CalendarRange, FileText, HandCoins, Layers, Receipt, Scale, Wallet, type LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/common/page";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { RunsTab } from "@/components/payroll/runs-tab";
import { AllPayslipsTab, MyPayslipsTab } from "@/components/payroll/payslips-tab";
import { PoliciesTab } from "@/components/payroll/policies-tab";
import { ElementsTab } from "@/components/payroll/elements-tab";
import { LoansTab } from "@/components/payroll/loans-tab";
import { useAuth } from "@/hooks/use-auth";

type Tab = { value: string; label: string; icon: LucideIcon; perms?: string[]; Component: () => React.ReactNode };



// Order follows the monthly cycle: rules → salary elements → advances → run → payslips
const HR_TABS: Tab[] = [
  { value: "runs", label: "payrollRuns", icon: CalendarRange, perms: ["payroll.runs.view"], Component: RunsTab },
  { value: "slips", label: "allPayslips", icon: FileText, perms: ["payroll.payslips.view"], Component: AllPayslipsTab },
  { value: "policies", label: "payrollPolicies", icon: Scale, perms: ["payroll.policies.manage"], Component: PoliciesTab },
  { value: "elements", label: "salaryElements", icon: Layers, perms: ["payroll.elements.manage"], Component: ElementsTab },
  { value: "loans", label: "loans", icon: HandCoins, perms: ["payroll.loans.manage"], Component: LoansTab },
];
const MINE: Tab = { value: "mine", label: "myPayslips", icon: Receipt, Component: MyPayslipsTab };

export default function PayrollPage() {
  const t = useTranslations("App");
  const { user, can } = useAuth();
  const staffTabs = HR_TABS.filter((tab) => can(...(tab.perms ?? [])));
  const hr = staffTabs.length > 0;
  const tabs = [...staffTabs, ...(user?.employee_id ? [MINE] : [])];

  return (
    <div className="space-y-6">
      <PageHeader title={t("payroll")} subtitle={t(hr ? "payrollSubtitleHr" : "payrollSubtitle")} icon={Wallet} />
      {tabs.length <= 1 ? (
        tabs[0] ? <OnlyTab tab={tabs[0]} /> : null
      ) : (
        <Tabs key={tabs[0]?.value} defaultValue={tabs[0]?.value}>
          <div className="-mx-1 overflow-x-auto px-1 pb-1">
            <TabsList className="flex h-auto w-max min-w-full justify-start gap-1 rounded-xl border border-white/[0.06] bg-slate-900/60 p-1.5">
              {tabs.map(({ value, label, icon: Icon }) => (
                <TabsTrigger
                  key={value}
                  value={value}
                  className="gap-2 rounded-lg px-4 py-2 text-slate-400 hover:bg-white/[0.04] hover:text-slate-200 data-[state=active]:bg-violet-600 data-[state=active]:text-white data-[state=active]:on-accent data-[state=active]:shadow-lg data-[state=active]:shadow-violet-900/40 dark:data-[state=active]:bg-violet-600 dark:data-[state=active]:text-white data-[state=active]:on-accent"
                >
                  <Icon className="h-4 w-4" />
                  {t(label)}
                </TabsTrigger>
              ))}
            </TabsList>
          </div>
          {tabs.map(({ value, Component }) => (
            <TabsContent key={value} value={value} className="mt-5">
              <Component />
            </TabsContent>
          ))}
        </Tabs>
      )}
    </div>
  );
}

function OnlyTab({ tab }: { tab: Tab }) {
  const Component = tab.Component;
  return <Component />;
}
