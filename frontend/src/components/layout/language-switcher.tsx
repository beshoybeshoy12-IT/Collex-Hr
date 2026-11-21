"use client";

import { useLocale } from "next-intl";
import { usePathname, useRouter } from "@/i18n/navigation";

export const LANGUAGES = [
  { code: "ar", label: "العربية" },
  { code: "en", label: "English" },
] as const;

/** Same page (and filters) in another language; next-intl also stores the choice in its cookie. */
export function useSwitchLocale() {
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  return (next: string) => {
    if (next === locale) return;
    router.replace(`${pathname}${window.location.search}`, { locale: next });
  };
}
