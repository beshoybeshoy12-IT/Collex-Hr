import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const CURRENCY = process.env.NEXT_PUBLIC_CURRENCY || "EGP";

/** API decimals arrive as strings — always go through this before doing maths. */
export function num(value: string | number | null | undefined): number {
  const n = typeof value === "number" ? value : parseFloat(value ?? "");
  return Number.isFinite(n) ? n : 0;
}

export function formatCurrency(amount: string | number | null | undefined): string {
  return new Intl.NumberFormat("en-EG", {
    style: "currency",
    currency: CURRENCY,
    maximumFractionDigits: 2,
  }).format(num(amount));
}

export function formatNumber(value: string | number | null | undefined, digits = 0): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: digits }).format(num(value));
}

/** Always DD/MM/YYYY, whatever the browser's locale. */
export function formatDate(date: string | Date | null | undefined): string {
  if (!date) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(date));
}

export type Clock = "24h" | "12h";
let clock: Clock = "24h";

/** The company's clock (System settings → time format); set by ClockSync. */
export function setClock(next: Clock) {
  clock = next;
}

export function getClock(): Clock {
  return clock;
}

/** Hours and minutes on the company's clock: 14:30, or 2:30 PM (2:30 م in Arabic). */
export function clockTime(hours: number, minutes: number): string {
  const mm = String(minutes).padStart(2, "0");
  if (clock === "24h") return `${String(hours).padStart(2, "0")}:${mm}`;
  const ar = typeof document !== "undefined" && document.documentElement.lang === "ar";
  const pm = hours >= 12;
  return `${hours % 12 || 12}:${mm} ${pm ? (ar ? "م" : "PM") : ar ? "ص" : "AM"}`;
}

/** A timestamp, or a bare "HH:MM[:SS]" time, on the company's clock. */
export function formatTime(date: string | Date | null | undefined): string {
  if (!date) return "—";
  if (typeof date === "string") {
    const bare = /^(\d{1,2}):(\d{2})/.exec(date);
    if (bare) return clockTime(Number(bare[1]), Number(bare[2]));
  }
  const d = new Date(date);
  if (Number.isNaN(d.getTime())) return "—";
  return clockTime(d.getHours(), d.getMinutes());
}

/** Local "HH:MM" (24-hour, for form values) of a timestamp. */
export function inputTime(date: string | Date | null | undefined): string {
  if (!date) return "";
  const d = new Date(date);
  if (Number.isNaN(d.getTime())) return "";
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export function monthName(month: number, locale = "en"): string {
  return new Date(2000, month - 1, 1).toLocaleString(locale, { month: "long" });
}

export function getInitials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .map((n) => n[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}

/** Trigger a browser download for a Blob. */
export function saveBlob(data: BlobPart, filename: string, type?: string) {
  const url = window.URL.createObjectURL(new Blob([data], type ? { type } : undefined));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}
