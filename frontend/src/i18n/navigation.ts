/**
 * Locale-aware Link / router: `href="/dashboard/leaves"` stays in the current
 * language (/en/... or /ar/...). Plain next/link sends un-prefixed URLs, and the
 * proxy then picks the language from the cookie / browser instead.
 */
import { createNavigation } from "next-intl/navigation";
import { routing } from "./routing";

export const { Link, redirect, usePathname, useRouter, getPathname } = createNavigation(routing);

/** "/login" → "/ar/login" for hard redirects outside React (e.g. the API client). */
export function localizedPath(path: string): string {
  if (typeof window === "undefined") return path;
  const current = window.location.pathname.split("/")[1];
  const locale = (routing.locales as readonly string[]).includes(current) ? current : routing.defaultLocale;
  return `/${locale}${path}`;
}
