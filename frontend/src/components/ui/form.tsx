"use client";

import * as React from "react";
import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

const fieldBase =
  "w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-violet-500/50 focus:outline-none focus:ring-2 focus:ring-violet-500/50 disabled:opacity-50";

/** A small "!" beside a label; its explanation shows on hover or keyboard focus. */
export function InfoTip({ text }: { text: string }) {
  return (
    <span className="group relative inline-flex align-middle" onClick={(e) => e.preventDefault()}>
      <span tabIndex={0} role="img" aria-label={text}
        className="inline-flex h-5 w-5 cursor-help items-center justify-center rounded-full text-violet-400 transition-colors hover:bg-violet-500/15 focus-visible:bg-violet-500/15 focus-visible:outline-none">
        <AlertCircle className="h-4 w-4" />
      </span>
      <span role="tooltip"
        className="pointer-events-none invisible absolute start-0 top-full z-30 mt-1.5 w-72 rounded-xl border border-white/10 bg-slate-900 p-3 whitespace-pre-line text-xs font-normal leading-relaxed text-slate-200 opacity-0 shadow-xl transition-opacity group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100">
        {text}
      </span>
    </span>
  );
}

export function Field({
  label,
  error,
  hint,
  info,
  children,
  className,
}: {
  label: string;
  error?: string;
  hint?: string;
  /** a longer explanation, behind a "!" beside the label */
  info?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("block space-y-1.5", className)}>
      <span className="flex items-center gap-1 text-sm font-medium text-slate-300">{label}{info && <InfoTip text={info} />}</span>
      {children}
      {hint && !error && <span className="block text-xs text-slate-500">{hint}</span>}
      {error && <span className="block text-xs text-red-400">{error}</span>}
    </label>
  );
}

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...props }, ref) => (
    <select ref={ref} className={cn(fieldBase, "h-10 [&_optgroup]:bg-slate-900 [&_optgroup]:text-slate-400 [&_option]:bg-slate-900 [&_option]:text-white", className)} {...props}>
      {children}
    </select>
  )
);
Select.displayName = "Select";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => <textarea ref={ref} rows={3} className={cn(fieldBase, className)} {...props} />
);
Textarea.displayName = "Textarea";

export function FormError({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div className="flex items-start gap-2 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-400">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function Checkbox({ label, info, ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string; info?: string }) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-300">
      <input type="checkbox" className="h-4 w-4 rounded border-white/20 bg-white/5 accent-violet-600" {...props} />
      {label}
      {info && <InfoTip text={info} />}
    </label>
  );
}
