"use client";

import { useTranslations } from "next-intl";
import { Building2, CalendarClock, IdCard, KeyRound, Layers, Monitor, TabletSmartphone, type LucideIcon } from "lucide-react";
import { RoleGuard } from "@/components/auth/role-guard";
import { PageHeader } from "@/components/common/page";
import { DIRECTORY } from "@/lib/access";

export type SectionItem = { name: string; href: string; icon: LucideIcon; perms: string[] };

/** Sidebar drop-down "Users & permissions": who uses the web dashboard, and with what rights. */
export const USERS_SECTION: SectionItem[] = [
  { name: "usersWeb", href: "/dashboard/users", icon: Monitor, perms: ["users.accounts.view"] },
  { name: "usersRoles", href: "/dashboard/users/roles", icon: KeyRound, perms: ["users.roles.view"] },
];

/** Sidebar drop-down "Employees": the staff file (with their app sign-in), their shift schedule and their phones. */
export const EMPLOYEES_SECTION: SectionItem[] = [
  { name: "employeeFiles", href: "/dashboard/employees", icon: IdCard, perms: [...DIRECTORY, "team.members.view"] },
  { name: "employeeShifts", href: "/dashboard/employees/shifts", icon: CalendarClock, perms: ["employees.shifts.view"] },
  { name: "employeePhones", href: "/dashboard/employees/phones", icon: TabletSmartphone, perms: ["users.devices.view"] },
];

/** Sidebar drop-down "Organization structure": the units tree, and the job grades with their jobs. */
export const STRUCTURE_SECTION: SectionItem[] = [
  { name: "structureUnits", href: "/dashboard/structure", icon: Building2, perms: ["structure.units.view"] },
  { name: "structureGrades", href: "/dashboard/structure/grades", icon: Layers, perms: ["structure.units.view"] },
];

const GROUPS = [
  { title: "users", items: USERS_SECTION },
  { title: "employees", items: EMPLOYEES_SECTION },
  { title: "structure", items: STRUCTURE_SECTION },
];

export function UsersSection({ name, children }: { name: string; children: React.ReactNode }) {
  const t = useTranslations("Navigation");
  const group = GROUPS.find((g) => g.items.some((i) => i.name === name))!;
  const item = group.items.find((i) => i.name === name)!;
  return (
    <RoleGuard permissions={item.perms}>
      <div className="space-y-6">
        <PageHeader title={t(name)} subtitle={t(group.title)} icon={item.icon} />
        {children}
      </div>
    </RoleGuard>
  );
}
