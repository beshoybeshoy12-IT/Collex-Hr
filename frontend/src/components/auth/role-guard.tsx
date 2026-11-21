"use client";

import { useEffect } from "react";
import { useRouter } from "@/i18n/navigation";
import { useTranslations } from "next-intl";
import { useAuth } from "@/hooks/use-auth";
import type { UserRole } from "@/types";

interface RoleGuardProps {
  children: React.ReactNode;
  /** Access levels allowed in (used when `permissions` is not given). */
  allowedRoles?: UserRole[];
  /** Any of these permission codes lets the user in. */
  permissions?: string[];
  fallback?: React.ReactNode;
}

/**
 * Client-side guard for pages that need a permission (or access level).
 * The API enforces the same rules; this only avoids showing dead pages.
 */
export function RoleGuard({ children, allowedRoles, permissions, fallback }: RoleGuardProps) {
  const { isAuthenticated, isLoading, hasRole, can } = useAuth();
  const t = useTranslations("App");
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  if (isLoading) {
    return (
      fallback || (
        <div className="flex h-[50vh] items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-violet-500 border-t-transparent" />
        </div>
      )
    );
  }

  if (!isAuthenticated) return null;

  const allowed = permissions ? can(...permissions) : hasRole(allowedRoles ?? []);
  if (!allowed) {
    return (
      <div className="flex h-[50vh] flex-col items-center justify-center gap-4">
        <div className="rounded-2xl border border-red-500/20 bg-red-500/10 p-8 text-center backdrop-blur-xl">
          <h2 className="text-xl font-bold text-red-400">{t("accessDenied")}</h2>
          <p className="mt-2 text-sm text-slate-400">{t("accessDeniedHint")}</p>
          <button
            onClick={() => router.push("/dashboard")}
            className="mt-4 rounded-lg bg-white/5 px-4 py-2 text-sm text-white transition-colors hover:bg-white/10"
          >
            {t("goToDashboard")}
          </button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
