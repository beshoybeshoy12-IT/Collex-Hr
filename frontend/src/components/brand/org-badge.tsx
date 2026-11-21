"use client";

import { useQuery } from "@tanstack/react-query";
import { useLocale } from "next-intl";
import { orgService } from "@/services/org";
import { cn } from "@/lib/utils";

/** The organization's own logo and name (set in Organization → General), next to the Collex HR brand. */
export function OrgBadge({ variant, collapsed }: { variant: "sidebar" | "login"; collapsed?: boolean }) {
  const ar = useLocale() === "ar";
  const { data } = useQuery({ queryKey: ["branding"], queryFn: orgService.branding, staleTime: 5 * 60 * 1000 });
  if (!data) return null;
  const name = (ar ? data.company_name_ar || data.company_name_en : data.company_name_en || data.company_name_ar) || "";
  if (!name && !data.has_logo) return null;
  const logo = data.has_logo ? orgService.brandingLogoSrc(data.version) : null;

  if (variant === "login") {
    return (
      <div className="mb-6 flex items-center justify-center gap-3">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {logo && <img src={logo} alt={name} className="h-12 max-w-[9rem] rounded-lg bg-white object-contain p-1.5" />}
        {name && <p className="text-lg font-semibold text-white">{name}</p>}
      </div>
    );
  }
  return (
    <div className={cn("flex items-center gap-2.5", collapsed && "justify-center")} title={name}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {logo && <img src={logo} alt={name} className="h-8 w-8 shrink-0 rounded-md bg-white object-contain p-0.5" />}
      {!collapsed && name && <p className="min-w-0 truncate text-sm font-medium text-slate-200">{name}</p>}
    </div>
  );
}
