"use client";

import { Menu } from "lucide-react";
import { useUIStore } from "@/store";
import { NotificationBell } from "./notification-bell";
import { UserMenu } from "./user-menu";

export function Header() {
  const { toggleSidebar } = useUIStore();

  return (
    <header className="sticky top-0 z-40 flex h-16 items-center justify-between border-b border-white/[0.06] bg-slate-950/80 px-6 backdrop-blur-2xl">
      {/* Left */}
      <div className="flex items-center gap-4">
        <button
          onClick={toggleSidebar}
          className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-white/[0.04] hover:text-white lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
      </div>

      {/* Right: notifications, then the account menu (profile, language, theme, sign out) */}
      <div className="flex items-center gap-3">
        <NotificationBell />
        <div className="h-8 w-px bg-white/[0.06]" />
        <UserMenu />
      </div>
    </header>
  );
}
