"use client";

import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { Building2, CalendarDays, Clock, MapPin, Megaphone, SlidersHorizontal, type LucideIcon } from "lucide-react";
import { RoleGuard } from "@/components/auth/role-guard";
import { useAuth } from "@/hooks/use-auth";
import { EditGate } from "@/components/auth/edit-gate";
import { PageHeader } from "@/components/common/page";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { LocationsTab } from "@/components/organization/locations-tab";
import { HolidaysTab, ShiftsTab } from "@/components/organization/calendar-tabs";
import { AnnouncementsTab } from "@/components/organization/announcements-tab";
import { GeneralTab } from "@/components/organization/general-tab";

/** Each tab: who may open it (`perms`) and who may change it (`edit`); the others see it read-only. */
const TABS: { value: string; label: string; icon: LucideIcon; perms: string[]; edit: string; Component: () => React.ReactNode }[] = [
  { value: "general", label: "general", icon: SlidersHorizontal, perms: ["organization.general.view"], edit: "organization.general.edit", Component: GeneralTab },
  { value: "locations", label: "workLocations", icon: MapPin, perms: ["organization.locations.view"], edit: "organization.locations.edit", Component: LocationsTab },
  { value: "shifts", label: "shifts", icon: Clock, perms: ["organization.shifts.view"], edit: "organization.shifts.edit", Component: ShiftsTab },
  { value: "holidays", label: "holidays", icon: CalendarDays, perms: ["organization.holidays.view"], edit: "organization.holidays.edit", Component: HolidaysTab },
  { value: "announcements", label: "announcements", icon: Megaphone, perms: ["organization.announcements.publish"], edit: "organization.announcements.publish", Component: AnnouncementsTab },
];

export default function OrganizationPage() {
  const t = useTranslations("App");
  const { can } = useAuth();
  const tabs = TABS.filter((tab) => can(...tab.perms));
  const wanted = useSearchParams().get("tab");
  const first = tabs.find((tab) => tab.value === wanted)?.value ?? tabs[0]?.value;
  return (
    <RoleGuard permissions={["organization.general.view", "organization.locations.view", "organization.shifts.view", "organization.holidays.view", "organization.announcements.publish"]}>
      <div className="space-y-6">
        <PageHeader title={t("organization")} subtitle={t("organizationSubtitle")} icon={Building2} />
        <Tabs key={first} defaultValue={first}>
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
          {tabs.map(({ value, edit, Component }) => (
            <TabsContent key={value} value={value} className="mt-5">
              <EditGate edit={edit}><Component /></EditGate>
            </TabsContent>
          ))}
        </Tabs>
      </div>
    </RoleGuard>
  );
}
