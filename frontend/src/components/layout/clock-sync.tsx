"use client";

import { Fragment, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { orgService } from "@/services/org";
import { setClock, type Clock } from "@/lib/utils";

const KEY = "collex.clock";

/**
 * Applies the company's time format (24h / 12h) to every time on the pages.
 * The last known format is remembered so pages open in it; when it changes the
 * pages re-render once with the new one.
 */
export function ClockSync({ children }: { children: React.ReactNode }) {
  const [clock, setState] = useState<Clock>(() => {
    try {
      return typeof window !== "undefined" && localStorage.getItem(KEY) === "12h" ? "12h" : "24h";
    } catch {
      return "24h";
    }
  });
  const { data } = useQuery({ queryKey: ["system-settings"], queryFn: orgService.systemSettings, staleTime: 5 * 60_000 });

  useEffect(() => {
    const next = data?.time_format;
    if (next && next !== clock) {
      setState(next);
      try {
        localStorage.setItem(KEY, next);
      } catch {
        // storage blocked: the format is fetched again next time
      }
    }
  }, [data, clock]);

  setClock(clock);
  return <Fragment key={clock}>{children}</Fragment>;
}
