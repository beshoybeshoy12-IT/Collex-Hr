"use client";

import { useUIStore } from "@/store";
import { cn } from "@/lib/utils";
import { Sidebar } from "./sidebar";
import { Header } from "./header";
import { ClockSync } from "./clock-sync";
import { useEffect } from "react";
import { useAuth } from "@/hooks/use-auth";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const { sidebarCollapsed } = useUIStore();
  const { user, logout } = useAuth();
  const noWeb = user?.web_access === false;

  // an employee-level session (e.g. from before this rule): sign out quietly,
  // the login page then says nothing more than for a wrong password
  useEffect(() => {
    if (noWeb) logout();
  }, [noWeb, logout]);
  if (noWeb) return null;

  return (
    <div className="min-h-screen bg-slate-950">
      <Sidebar />

      <div
        className={cn(
          "relative min-h-screen transition-all duration-300",
          sidebarCollapsed ? "ms-[72px]" : "ms-[17.5rem]"
        )}
      >
        <Header />
        <main className="p-6"><ClockSync>{children}</ClockSync></main>
      </div>
    </div>
  );
}
