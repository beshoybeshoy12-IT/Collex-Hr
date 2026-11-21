"use client";

import { DirectionProvider } from "@radix-ui/react-direction";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useLocale } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { useAuthStore, useUIStore } from "@/store";

export function Providers({ children }: { children: React.ReactNode }) {
  // Radix primitives (Tabs, Select, menus) default to LTR and set dir="ltr" on
  // their own root, which flips whole tabbed pages in Arabic.
  const locale = useLocale();
  const dir = locale === "ar" ? "rtl" : "ltr";
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      })
  );

  // the API answers in the page's language (unit and job-title names): fetch again after a switch
  const shownLocale = useRef(locale);
  useEffect(() => {
    if (shownLocale.current === locale) return;
    shownLocale.current = locale;
    queryClient.invalidateQueries();
  }, [locale, queryClient]);

  useEffect(() => {
    useAuthStore.persist.rehydrate();
    useUIStore.persist.rehydrate();
    // the inline script in the root layout applies the saved theme before paint;
    // this keeps <html> in sync when it is toggled
    const apply = (theme: "light" | "dark") => document.documentElement.classList.toggle("theme-light", theme === "light");
    apply(useUIStore.getState().theme);
    return useUIStore.subscribe((s) => apply(s.theme));
  }, []);

  return (
    <DirectionProvider dir={dir}>
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    </DirectionProvider>
  );
}
