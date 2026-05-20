"use client";

import { useUIStore } from "@/store";
import { cn } from "@/lib/utils";
import { Sidebar } from "./sidebar";
import { Header } from "./header";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const { sidebarCollapsed } = useUIStore();

  return (
    <div className="min-h-screen bg-slate-950">
      {/* Background grid pattern */}
      <div className="fixed inset-0 bg-[url('/grid.svg')] bg-center opacity-[0.02]" />
      {/* Ambient gradient */}
      <div className="fixed inset-0 bg-gradient-to-br from-violet-950/20 via-transparent to-indigo-950/20" />

      <Sidebar />

      <div
        className={cn(
          "relative min-h-screen transition-all duration-300",
          sidebarCollapsed ? "ms-[72px]" : "ms-64"
        )}
      >
        <Header />
        <main className="p-6">{children}</main>
      </div>
    </div>
  );
}
