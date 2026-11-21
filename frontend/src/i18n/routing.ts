import { defineRouting } from "next-intl/routing";
import { defaultLocale, locales } from "./config";

/** One routing definition for the proxy and for locale-aware navigation. */
export const routing = defineRouting({
  locales,
  defaultLocale,
  localePrefix: "always",
});
