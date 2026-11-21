"use client";

import { useTranslations } from "next-intl";
import { Monitor, Smartphone, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export type SignInPatch = { web_enabled?: boolean; app_enabled?: boolean };

/**
 * Where an account signs in: the web dashboard, the mobile app, or both.
 * Two switches, each an icon; set per account, apart from the access level.
 */
export function SignInToggles({
  name,
  web,
  app,
  onChange,
  disabled,
  lockWeb,
}: {
  name: string;
  web: boolean;
  app: boolean;
  /** absent = read only */
  onChange?: (patch: SignInPatch) => void;
  disabled?: boolean;
  /** a Super Admin always reaches the web */
  lockWeb?: boolean;
}) {
  const t = useTranslations("App");
  const flip = (key: keyof SignInPatch, on: boolean, label: string) => {
    if (!onChange) return;
    // closing a side signs the account out of it, so ask first
    if (on && !window.confirm(t("confirmCloseSignIn", { name, where: label }))) return;
    onChange({ [key]: !on });
  };
  const chip = (key: keyof SignInPatch, on: boolean, Icon: LucideIcon, label: string, locked = false) => {
    const editable = Boolean(onChange) && !locked;
    return (
      <button
        type="button"
        disabled={!editable || disabled}
        aria-pressed={on}
        aria-label={`${label}: ${on ? t("signInOpen") : t("signInClosed")}`}
        title={`${label}: ${on ? t("signInOpen") : t("signInClosed")}${editable ? ` · ${t("clickToToggle")}` : ""}`}
        onClick={() => flip(key, on, label)}
        className={cn(
          "inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors",
          on ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-400" : "border-white/10 bg-transparent text-slate-600",
          editable && !disabled ? "cursor-pointer hover:border-white/30" : "cursor-default",
          disabled && "opacity-60"
        )}
      >
        <Icon className="h-4 w-4" />
      </button>
    );
  };
  return (
    <div className="flex items-center gap-1.5">
      {chip("web_enabled", web, Monitor, t("signInWeb"), lockWeb)}
      {chip("app_enabled", app, Smartphone, t("signInApp"))}
    </div>
  );
}
