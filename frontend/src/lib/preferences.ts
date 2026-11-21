/**
 * The account remembers its last language and appearance (light / dark): every
 * change is saved on the account, and every sign-in (on any device) restores it.
 */
import apiClient from "@/services/api-client";
import { useAuthStore, useUIStore } from "@/store";
import type { User } from "@/types";

export type Preferences = { preferred_language?: "ar" | "en"; preferred_theme?: "light" | "dark" };

/** Keep a choice on the account (in the background; the screen has already changed). */
export function savePreferences(patch: Preferences) {
  const { user, setUser } = useAuthStore.getState();
  if (!user) return;
  setUser({ ...user, ...patch });
  apiClient.patch("/auth/profile/", patch).catch(() => undefined);
}

/** Apply the account's saved appearance now. */
export function applySavedTheme(user: Pick<User, "preferred_theme">) {
  const { theme, setTheme } = useUIStore.getState();
  if (user.preferred_theme && user.preferred_theme !== theme) setTheme(user.preferred_theme);
}

/** The current page's address in another language ("/en/dashboard?x" → "/ar/dashboard?x"). */
export function hrefInLocale(locale: string) {
  const parts = window.location.pathname.split("/");
  parts[1] = locale;
  return parts.join("/") + window.location.search;
}

let restored = false;

/** Once per page load: bring back the account's language and appearance if this browser differs. */
export function restoreSavedPreferences(user: User) {
  if (restored || typeof window === "undefined") return;
  restored = true;
  if (!user.preferred_theme) {
    // the account has never saved its web preferences: keep what this browser shows now
    const shown = document.documentElement.classList.contains("theme-light") ? "light" : "dark";
    savePreferences({ preferred_theme: shown, preferred_language: document.documentElement.lang === "en" ? "en" : "ar" });
    return;
  }
  applySavedTheme(user);
  const lang = user.preferred_language;
  if (lang && document.documentElement.lang && lang !== document.documentElement.lang) {
    window.location.replace(hrefInLocale(lang));
  }
}
