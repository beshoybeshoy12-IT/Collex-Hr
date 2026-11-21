"use client";

import { useEffect, useRef, useState } from "react";
import { useLocale } from "next-intl";
import { CalendarDays } from "lucide-react";
import { cn } from "@/lib/utils";

const pad = (n: number) => String(n).padStart(2, "0");

/** "YYYY-MM-DD" → "DD/MM/YYYY"; "" for anything else. */
const toDisplay = (iso?: string | null) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? "");
  return m ? `${m[3]}/${m[2]}/${m[1]}` : "";
};

/** "DD/MM/YYYY" → "YYYY-MM-DD", or null when it isn't a real date. */
function toIso(text: string): string | null {
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text.trim());
  if (!m) return null;
  const [d, mo, y] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const dt = new Date(Date.UTC(y, mo - 1, d));
  if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return null;
  return `${y}-${pad(mo)}-${pad(d)}`;
}

/** Slashes go in by themselves while typing digits ("23102026" → "23/10/2026"). */
function mask(raw: string) {
  if (raw.includes("/")) return raw.replace(/[^\d/]/g, "").slice(0, 10);
  const digits = raw.replace(/\D/g, "").slice(0, 8);
  return [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4)].filter(Boolean).join("/");
}

/**
 * A date field shown and typed as DD/MM/YYYY whatever the browser's locale, with
 * the browser's calendar behind the icon. The value is "YYYY-MM-DD" (as the API
 * expects); "" = empty.
 */
export function DateInput({
  value,
  onChange,
  min,
  max,
  required,
  disabled,
  className,
  title,
  "aria-label": ariaLabel,
}: {
  value: string | null | undefined;
  onChange: (value: string) => void;
  min?: string;
  max?: string;
  required?: boolean;
  disabled?: boolean;
  className?: string;
  title?: string;
  "aria-label"?: string;
}) {
  const ar = useLocale() === "ar";
  const [text, setText] = useState(toDisplay(value));
  const [seen, setSeen] = useState(value);
  const textRef = useRef<HTMLInputElement>(null);
  const pickerRef = useRef<HTMLInputElement>(null);

  // the value changed from outside (calendar, reset, a record loaded into the form)
  if (value !== seen) {
    setSeen(value);
    if (toIso(text) !== (value || null)) setText(toDisplay(value));
  }

  // block the form on a half-typed or out-of-range date
  useEffect(() => {
    const iso = toIso(text);
    let message = "";
    if (text && !iso) message = ar ? "أدخل التاريخ بصيغة يوم/شهر/سنة، مثل 23/10/2026" : "Enter the date as dd/mm/yyyy, e.g. 23/10/2026";
    else if (iso && min && iso < min) message = ar ? `يجب ألا يسبق التاريخ ${toDisplay(min)}` : `The date can't be before ${toDisplay(min)}`;
    else if (iso && max && iso > max) message = ar ? `يجب ألا يتجاوز التاريخ ${toDisplay(max)}` : `The date can't be after ${toDisplay(max)}`;
    textRef.current?.setCustomValidity(message);
  }, [text, min, max, ar]);

  const type = (raw: string) => {
    const next = mask(raw);
    setText(next);
    if (!next) onChange("");
    else {
      const iso = toIso(next);
      if (iso) onChange(iso);
    }
  };

  const openCalendar = () => {
    const picker = pickerRef.current;
    if (!picker || disabled) return;
    try {
      picker.showPicker();
    } catch {
      picker.focus();
    }
  };

  return (
    <div className={cn("relative w-full", className)}>
      <input
        ref={textRef}
        dir="ltr"
        inputMode="numeric"
        autoComplete="off"
        placeholder="dd/mm/yyyy"
        title={title}
        aria-label={ariaLabel ?? title}
        required={required}
        disabled={disabled}
        value={text}
        onChange={(e) => type(e.target.value)}
        className={cn(
          "flex h-10 w-full rounded-lg border border-white/10 bg-white/5 py-2 text-sm tabular-nums text-white placeholder:text-slate-500 backdrop-blur-sm transition-colors",
          "focus:outline-none focus:ring-2 focus:ring-violet-500/50 focus:border-violet-500/50",
          "disabled:cursor-not-allowed disabled:opacity-50",
          ar ? "pl-10 pr-4 text-right" : "pl-4 pr-10"
        )}
      />
      <button
        type="button"
        tabIndex={-1}
        disabled={disabled}
        onClick={openCalendar}
        aria-label={ar ? "فتح التقويم" : "Open calendar"}
        className={cn(
          "absolute top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-slate-400 transition-colors hover:bg-white/10 hover:text-white disabled:pointer-events-none",
          ar ? "left-1" : "right-1"
        )}
      >
        <CalendarDays className="h-4 w-4" />
      </button>
      {/* the browser's own calendar, opened from the icon; never shown or typed in */}
      <input
        ref={pickerRef}
        type="date"
        tabIndex={-1}
        aria-hidden
        min={min}
        max={max}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        className={cn("pointer-events-none absolute bottom-0 h-0 w-8 opacity-0", ar ? "left-1" : "right-1")}
      />
    </div>
  );
}
