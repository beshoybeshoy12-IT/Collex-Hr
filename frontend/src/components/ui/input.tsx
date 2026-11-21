"use client";

import * as React from "react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";

const ARABIC = /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/g;
const EASTERN_DIGITS = "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹";

/** Arabic-Indic / Persian digits as 0-9. */
function latinDigits(value: string) {
  return value.replace(/[٠-٩۰-۹]/g, (d) => String(EASTERN_DIGITS.indexOf(d) % 10));
}

/**
 * What a field accepts:
 * - "digits": numbers only (phone numbers); Arabic digits are taken as 0-9.
 * - "noArabic": anything but Arabic characters (passwords, typed in Latin letters).
 * `type="tel"` means "digits" and `type="password"` means "noArabic" unless told otherwise.
 */
export type InputRule = "digits" | "noArabic";

const RULES: Record<InputRule, { convert: (v: string) => string; keep: (v: string) => string; message: string }> = {
  digits: { convert: latinDigits, keep: (v) => v.replace(/\D/g, ""), message: "onlyDigitsAllowed" },
  noArabic: { convert: (v) => v, keep: (v) => v.replace(ARABIC, ""), message: "noArabicInPassword" },
};

export type InputProps = React.InputHTMLAttributes<HTMLInputElement> & { allow?: InputRule };

const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type, allow, onChange, onBlur, inputMode, ...props }, ref) => {
    const t = useTranslations("App");
    const ruleName = allow ?? (type === "tel" ? "digits" : type === "password" ? "noArabic" : undefined);
    const timer = React.useRef<ReturnType<typeof setTimeout>>(undefined);

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
      if (ruleName) {
        const rule = RULES[ruleName];
        const el = e.target;
        const raw = el.value;
        const converted = rule.convert(raw);
        const clean = rule.keep(converted);
        if (clean !== raw) {
          const caret = rule.keep(rule.convert(raw.slice(0, el.selectionStart ?? raw.length))).length;
          el.value = clean;
          try { el.setSelectionRange(caret, caret); } catch { /* not every input type has a caret */ }
        }
        clearTimeout(timer.current);
        if (clean !== converted) {
          // say why the key did nothing; the note clears itself so it never blocks saving
          el.setCustomValidity(t(rule.message));
          el.reportValidity();
          timer.current = setTimeout(() => el.setCustomValidity(""), 2500);
        } else {
          el.setCustomValidity("");
        }
      }
      onChange?.(e);
    };
    const handleBlur = (e: React.FocusEvent<HTMLInputElement>) => {
      if (ruleName) e.target.setCustomValidity("");
      onBlur?.(e);
    };

    return (
      <input
        type={type}
        inputMode={inputMode ?? (ruleName === "digits" ? "numeric" : undefined)}
        className={cn(
          "flex h-10 w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2 text-sm text-white placeholder:text-slate-500 backdrop-blur-sm transition-colors",
          "focus:outline-none focus:ring-2 focus:ring-violet-500/50 focus:border-violet-500/50",
          "disabled:cursor-not-allowed disabled:opacity-50",
          className
        )}
        ref={ref}
        onChange={handleChange}
        onBlur={handleBlur}
        {...props}
      />
    );
  }
);
Input.displayName = "Input";

export { Input };
