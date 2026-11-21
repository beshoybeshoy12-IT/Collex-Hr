"use client";

import { useState } from "react";
import { Link, usePathname } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import { useUIStore } from "@/store";
import { useAuth } from "@/hooks/use-auth";
import { useTranslations } from "next-intl";
import {
  LayoutDashboard,
  Users,
  Clock,
  Wallet,
  CalendarDays,
  Package,
  ChevronLeft,
  ChevronDown,
  Fingerprint,
  ClipboardList,
  Building2,
  UserCog,
  Gavel,
  Network,
  Landmark,
} from "lucide-react";
import { Logo } from "@/components/brand/logo";
import { OrgBadge } from "@/components/brand/org-badge";
import { EMPLOYEES_SECTION, STRUCTURE_SECTION, USERS_SECTION } from "@/components/users/users-section";

type NavItem = { name: string; href: string; icon: typeof Users; perms?: string[]; children?: NavItem[] };

// Each section has its own colour: a soft tile at rest, a solid one when open.
// Full class names (Tailwind only ships classes it can see written out).
const TONES: Record<string, { soft: string; solid: string; text: string }> = {
  dashboard: { soft: "bg-violet-500/15 text-violet-400", solid: "bg-violet-600", text: "text-violet-400" },
  users: { soft: "bg-fuchsia-500/15 text-fuchsia-400", solid: "bg-fuchsia-600", text: "text-fuchsia-400" },
  employees: { soft: "bg-sky-500/15 text-sky-400", solid: "bg-sky-600", text: "text-sky-400" },
  structure: { soft: "bg-indigo-500/15 text-indigo-400", solid: "bg-indigo-600", text: "text-indigo-400" },
  actions: { soft: "bg-rose-500/15 text-rose-400", solid: "bg-rose-600", text: "text-rose-400" },
  insurance: { soft: "bg-lime-500/15 text-lime-400", solid: "bg-lime-600", text: "text-lime-400" },
  attendance: { soft: "bg-emerald-500/15 text-emerald-400", solid: "bg-emerald-600", text: "text-emerald-400" },
  leaves: { soft: "bg-amber-500/15 text-amber-400", solid: "bg-amber-500", text: "text-amber-400" },
  requests: { soft: "bg-orange-500/15 text-orange-400", solid: "bg-orange-500", text: "text-orange-400" },
  payroll: { soft: "bg-green-500/15 text-green-400", solid: "bg-green-600", text: "text-green-400" },
  assets: { soft: "bg-teal-500/15 text-teal-400", solid: "bg-teal-600", text: "text-teal-400" },
  organization: { soft: "bg-blue-500/15 text-blue-400", solid: "bg-blue-600", text: "text-blue-400" },
  biometrics: { soft: "bg-cyan-500/15 text-cyan-400", solid: "bg-cyan-600", text: "text-cyan-400" },
};

/** The section icon in its coloured tile. */
function NavIcon({ item, active }: { item: NavItem; active: boolean }) {
  const tone = TONES[item.name] ?? TONES.dashboard;
  return (
    <span className={cn(
      "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors",
      active ? cn(tone.solid, "on-accent text-white shadow-md") : tone.soft
    )}>
      <item.icon className="h-[18px] w-[18px]" />
    </span>
  );
}

// `perms`: any of these permission codes shows the item; none = everyone.
// `children`: a drop-down group, shown when any child is allowed.
const navigation: NavItem[] = [
  { name: "dashboard", href: "/dashboard", icon: LayoutDashboard },
  { name: "users", href: "/dashboard/users", icon: UserCog, children: USERS_SECTION },
  { name: "structure", href: "/dashboard/structure", icon: Network, children: STRUCTURE_SECTION },
  { name: "employees", href: "/dashboard/employees", icon: Users, children: EMPLOYEES_SECTION },
  { name: "actions", href: "/dashboard/actions", icon: Gavel, perms: ["employees.actions.view", "team.members.view"] },
  { name: "insurance", href: "/dashboard/insurance", icon: Landmark, perms: ["payroll.statutory.manage"] },
  { name: "attendance", href: "/dashboard/attendance", icon: Clock },
  { name: "leaves", href: "/dashboard/leaves", icon: CalendarDays },
  { name: "requests", href: "/dashboard/requests", icon: ClipboardList },
  { name: "payroll", href: "/dashboard/payroll", icon: Wallet },
  { name: "assets", href: "/dashboard/assets", icon: Package, perms: ["assets.items.view", "assets.custody.view", "assets.cash.view", "assets.movements.view", "assets.categories.manage"] },
  { name: "organization", href: "/dashboard/organization", icon: Building2, perms: ["organization.general.view", "organization.locations.view", "organization.shifts.view", "organization.holidays.view", "organization.announcements.publish"] },
  { name: "biometrics", href: "/dashboard/biometrics", icon: Fingerprint, perms: ["biometrics.devices.view"] },
];

export function Sidebar() {
  const pathname = usePathname();
  const { sidebarCollapsed, toggleSidebarCollapse } = useUIStore();
  const { user, can } = useAuth();
  const t = useTranslations("Navigation");

  const allowed = (item: NavItem) => !!user && (!item.perms || can(...item.perms));
  const filteredNav = navigation
    .map((item) => (item.children ? { ...item, children: item.children.filter(allowed) } : item))
    .filter((item) => (item.children ? item.children.length > 0 : allowed(item)))
    // a group with a single allowed page is just a link (e.g. a manager's "Employees")
    .map((item) => (item.children?.length === 1 ? { ...item, href: item.children[0].href, children: undefined } : item));
  const path = pathname || "/";
  const matches = (href: string) => (href === "/dashboard" ? path === "/dashboard" : path === href || path.startsWith(href + "/"));
  // the deepest matching child wins (/dashboard/employees vs /dashboard/employees/phones)
  const activeChild = (item: NavItem) =>
    item.children?.filter((c) => matches(c.href)).sort((a, b) => b.href.length - a.href.length)[0];
  const [open, setOpen] = useState<Record<string, boolean>>({});

  return (
    <aside
      className={cn(
        "fixed inset-y-0 start-0 z-50 flex flex-col border-e border-white/[0.06] bg-slate-950/90 backdrop-blur-2xl transition-all duration-300",
        sidebarCollapsed ? "w-[72px]" : "w-[17.5rem]"
      )}
    >
      {/* Logo */}
      <div className={cn("flex h-16 items-center border-b border-white/[0.06] px-4", sidebarCollapsed && "justify-center px-0")}>
        <Logo collapsed={sidebarCollapsed} />
      </div>
      {/* the organization using it (its own name and logo) */}
      <div className={cn("border-b border-white/[0.06] px-4 py-3 empty:hidden", sidebarCollapsed && "px-0")}>
        <OrgBadge variant="sidebar" collapsed={sidebarCollapsed} />
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {filteredNav.map((item) => {
          if (item.children) {
            const current = activeChild(item);
            const expanded = !sidebarCollapsed && (open[item.name] ?? !!current);
            const groupClass = cn(
              "group flex w-full items-center gap-3 rounded-xl px-2 py-1.5 text-sm font-medium transition-all duration-200",
              current ? "text-white" : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
            );
            const icon = <NavIcon item={item} active={!!current} />;
            return (
              <div key={item.name}>
                {sidebarCollapsed ? (
                  // collapsed: the icon opens the first page of the group
                  <Link href={item.children[0].href} title={t(item.name)} className={cn(groupClass, "justify-center", current && "bg-white/[0.06]")}>
                    {icon}
                  </Link>
                ) : (
                  <button type="button" onClick={() => setOpen({ ...open, [item.name]: !expanded })} aria-expanded={expanded} className={groupClass}>
                    {icon}
                    <span className="min-w-0 flex-1 truncate text-start">{t(item.name)}</span>
                    <ChevronDown className={cn("h-4 w-4 shrink-0 text-slate-500 transition-transform duration-200", expanded && "rotate-180")} />
                  </button>
                )}
                {expanded && (
                  <div className="mt-1 space-y-0.5 border-s border-white/[0.08] ps-3 ms-6">
                    {item.children.map((child) => {
                      const active = child === current;
                      return (
                        <Link
                          key={child.name}
                          href={child.href}
                          className={cn(
                            "group flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-all duration-200",
                            active
                              ? "bg-white/[0.07] text-white"
                              : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
                          )}
                        >
                          <child.icon className={cn("h-4 w-4 shrink-0", active ? (TONES[item.name] ?? TONES.dashboard).text : "text-slate-500 group-hover:text-slate-300")} />
                          <span className="truncate">{t(child.name)}</span>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          }
          const isActive = matches(item.href);
          return (
            <Link
              key={item.name}
              href={item.href}
              title={sidebarCollapsed ? t(item.name) : undefined}
              className={cn(
                "group flex items-center gap-3 rounded-xl px-2 py-1.5 text-sm font-medium transition-all duration-200",
                sidebarCollapsed && "justify-center",
                isActive ? "bg-white/[0.06] text-white" : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
              )}
            >
              <NavIcon item={item} active={isActive} />
              {!sidebarCollapsed && <span className="truncate">{t(item.name)}</span>}
            </Link>
          );
        })}
      </nav>

      {/* Collapse Button */}
      <div className="border-t border-white/[0.06] p-3">
        <button
          onClick={toggleSidebarCollapse}
          className="flex w-full items-center justify-center rounded-xl p-2 text-slate-500 transition-colors hover:bg-white/[0.04] hover:text-white"
        >
          <ChevronLeft
            className={cn(
              "h-5 w-5 transition-transform duration-300",
              sidebarCollapsed && "rotate-180"
            )}
          />
        </button>
      </div>
    </aside>
  );
}
