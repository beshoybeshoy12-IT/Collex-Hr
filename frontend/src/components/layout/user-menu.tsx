"use client";

import { useLocale, useTranslations } from "next-intl";
import { Check, ChevronDown, Languages, LogOut, Moon, Sun, UserCog } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { useUIStore } from "@/store";
import { useRouter } from "@/i18n/navigation";
import { UserAvatar } from "@/components/common/user-avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { LANGUAGES, useSwitchLocale } from "./language-switcher";
import { savePreferences } from "@/lib/preferences";

/** Avatar menu: profile settings, language, light / dark mode, sign out. */
export function UserMenu() {
  const { user, logout } = useAuth();
  const t = useTranslations("App");
  const locale = useLocale();
  const router = useRouter();
  const switchLocale = useSwitchLocale();
  const { theme, setTheme } = useUIStore();
  if (!user) return null;

  const item = "flex cursor-pointer items-center gap-2.5 px-3 py-2 text-sm";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          className="flex items-center gap-3 rounded-xl p-1 pe-2 text-start transition-colors hover:bg-white/[0.04] focus:outline-none focus-visible:ring-2 focus-visible:ring-violet-500/50"
          aria-label={t("myAccount")}
        >
          <UserAvatar src={user.avatar} name={user.full_name || user.email} />
          <div className="hidden md:block">
            <p className="text-sm font-medium text-white">{user.first_name} {user.last_name}</p>
            <p className="text-[11px] text-slate-500">{user.access_role_name || t(`level_${user.role}`)}</p>
          </div>
          <ChevronDown className="hidden h-4 w-4 text-slate-500 md:block" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64 border-slate-800 bg-slate-900 p-1.5 text-slate-300">
        <DropdownMenuLabel className="px-3 py-2">
          <p className="truncate text-sm font-semibold text-white">{user.full_name || user.email}</p>
          <p className="truncate text-xs font-normal text-slate-500">{user.email}</p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator className="bg-white/[0.06]" />

        <DropdownMenuItem className={item} onClick={() => router.push("/dashboard/settings")}>
          <UserCog className="h-4 w-4 text-violet-400" /> {t("profileSettings")}
        </DropdownMenuItem>
        <DropdownMenuSeparator className="bg-white/[0.06]" />

        <DropdownMenuLabel className="flex items-center gap-2 px-3 pb-1 pt-2 text-[11px] font-medium text-slate-500">
          <Languages className="h-3.5 w-3.5" /> {t("language")}
        </DropdownMenuLabel>
        {LANGUAGES.map((l) => (
          <DropdownMenuItem key={l.code} className={cn(item, locale === l.code && "text-violet-300")} onClick={() => { savePreferences({ preferred_language: l.code }); switchLocale(l.code); }}>
            <Check className={cn("h-4 w-4", locale === l.code ? "opacity-100" : "opacity-0")} /> {l.label}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator className="bg-white/[0.06]" />

        <DropdownMenuLabel className="px-3 pb-1 pt-2 text-[11px] font-medium text-slate-500">{t("appearance")}</DropdownMenuLabel>
        <div className="mx-1 mb-1 grid grid-cols-2 gap-1 rounded-lg bg-white/[0.03] p-1">
          {([["dark", Moon, t("darkMode")], ["light", Sun, t("lightMode")]] as const).map(([value, Icon, label]) => (
            <button
              key={value}
              type="button"
              onClick={() => { setTheme(value); savePreferences({ preferred_theme: value }); }}
              className={cn(
                "flex items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs transition-colors",
                theme === value ? "on-accent bg-violet-600 text-white" : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-200"
              )}
            >
              <Icon className="h-3.5 w-3.5" /> {label}
            </button>
          ))}
        </div>
        <DropdownMenuSeparator className="bg-white/[0.06]" />

        <DropdownMenuItem className={cn(item, "text-red-400 focus:text-red-300")} onClick={logout}>
          <LogOut className="h-4 w-4" /> {t("logout")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
