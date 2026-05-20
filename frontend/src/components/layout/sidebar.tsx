"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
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
  Settings,
  ChevronLeft,
  Shield,
  Fingerprint,
} from "lucide-react";

const navigation = [
  { name: "dashboard", href: "/dashboard", icon: LayoutDashboard, roles: ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER", "EMPLOYEE"] },
  { name: "employees", href: "/dashboard/employees", icon: Users, roles: ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER"] },
  { name: "attendance", href: "/dashboard/attendance", icon: Clock, roles: ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER", "EMPLOYEE"] },
  { name: "payroll", href: "/dashboard/payroll", icon: Wallet, roles: ["SUPER_ADMIN", "HR_MANAGER"] },
  { name: "leaves", href: "/dashboard/leaves", icon: CalendarDays, roles: ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER", "EMPLOYEE"] },
  { name: "assets", href: "/dashboard/assets", icon: Package, roles: ["SUPER_ADMIN", "HR_MANAGER"] },
  { name: "biometrics", href: "/dashboard/biometrics", icon: Fingerprint, roles: ["SUPER_ADMIN", "HR_MANAGER"] },
  { name: "settings", href: "/dashboard/settings", icon: Settings, roles: ["SUPER_ADMIN"] },
];

export function Sidebar() {
  const pathname = usePathname();
  const { sidebarCollapsed, toggleSidebarCollapse } = useUIStore();
  const { user } = useAuth();
  const t = useTranslations("Navigation");

  const filteredNav = navigation.filter(
    (item) => user && item.roles.includes(user.role)
  );

  return (
    <aside
      className={cn(
        "fixed inset-y-0 start-0 z-50 flex flex-col border-e border-white/[0.06] bg-slate-950/90 backdrop-blur-2xl transition-all duration-300",
        sidebarCollapsed ? "w-[72px]" : "w-64"
      )}
    >
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 border-b border-white/[0.06] px-4">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 shadow-lg shadow-violet-500/20">
          <Shield className="h-5 w-5 text-white" />
        </div>
        {!sidebarCollapsed && (
          <div className="overflow-hidden">
            <h1 className="text-base font-bold tracking-tight text-white">
              HR Collex
            </h1>
            <p className="text-[10px] font-medium uppercase tracking-widest text-violet-400">
              HRMS Platform
            </p>
          </div>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {filteredNav.map((item) => {
          const isActive = pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.name}
              href={item.href}
              className={cn(
                "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-200",
                isActive
                  ? "bg-gradient-to-r from-violet-600/20 to-indigo-600/10 text-white shadow-lg shadow-violet-500/5 border border-violet-500/10"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-white"
              )}
            >
              <item.icon
                className={cn(
                  "h-5 w-5 shrink-0 transition-colors",
                  isActive ? "text-violet-400" : "text-slate-500 group-hover:text-slate-300"
                )}
              />
              {!sidebarCollapsed && <span>{t(item.name)}</span>}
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
