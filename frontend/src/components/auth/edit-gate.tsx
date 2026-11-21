"use client";

import { useTranslations } from "next-intl";
import { Eye } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";

/**
 * A screen the user may open but not change: shown read-only, every control
 * inside disabled. With the `edit` permission it renders as usual.
 * (The API refuses the change either way; this only avoids dead buttons.)
 */
export function EditGate({ edit, children }: { edit: string; children: React.ReactNode }) {
  const t = useTranslations("App");
  const { can } = useAuth();
  if (can(edit)) return <>{children}</>;
  return (
    <div className="space-y-4">
      <p className="flex items-center gap-2 rounded-lg border border-sky-500/20 bg-sky-500/10 px-3 py-2 text-sm text-sky-300">
        <Eye className="h-4 w-4 shrink-0" /> {t("viewOnlyNotice")}
      </p>
      <fieldset disabled className="min-w-0">{children}</fieldset>
    </div>
  );
}
