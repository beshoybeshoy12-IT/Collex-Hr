"use client";

import { useEffect, useState } from "react";
import { useLocale } from "next-intl";
import { DateInput } from "./date-input";
import { Select } from "./form";
import { getClock } from "@/lib/utils";

const pad = (n: number) => String(n).padStart(2, "0");
const MINUTES = Array.from({ length: 60 }, (_, i) => i);

/**
 * A time picker on the company's clock (24h, or 12h with AM/PM). The value is
 * always "HH:MM" in 24-hour form, as the API expects; "" = empty.
 */
export function TimeInput({ value, onChange, required }: { value: string; onChange: (value: string) => void; required?: boolean }) {
  const ar = useLocale() === "ar";
  const twelve = getClock() === "12h";
  const match = /^(\d{1,2}):(\d{2})/.exec(value ?? "");
  const h = match ? Number(match[1]) : null;
  const m = match ? Number(match[2]) : 0;
  const pm = h !== null && h >= 12;
  const emit = (hours: number, minutes: number) => onChange(`${pad(hours)}:${pad(minutes)}`);

  const hours = twelve ? Array.from({ length: 12 }, (_, i) => i + 1) : Array.from({ length: 24 }, (_, i) => i);
  const shownHour = h === null ? "" : String(twelve ? h % 12 || 12 : h);

  return (
    <div className="flex items-center gap-2" dir="ltr">
      <Select
        aria-label={ar ? "الساعة" : "Hour"}
        className="w-20"
        required={required}
        value={shownHour}
        onChange={(e) => {
          if (e.target.value === "") return onChange("");
          const picked = Number(e.target.value);
          emit(twelve ? (picked % 12) + (pm ? 12 : 0) : picked, m);
        }}
      >
        <option value="">--</option>
        {hours.map((n) => <option key={n} value={n}>{twelve ? n : pad(n)}</option>)}
      </Select>
      <span className="text-slate-500">:</span>
      <Select aria-label={ar ? "الدقيقة" : "Minute"} className="w-20" value={h === null ? "" : String(m)} disabled={h === null}
        onChange={(e) => h !== null && emit(h, Number(e.target.value))}>
        {h === null && <option value="">--</option>}
        {MINUTES.map((n) => <option key={n} value={n}>{pad(n)}</option>)}
      </Select>
      {twelve && (
        <Select aria-label={ar ? "صباحاً أو مساءً" : "AM or PM"} className="w-24" value={pm ? "pm" : "am"} disabled={h === null}
          onChange={(e) => h !== null && emit((h % 12) + (e.target.value === "pm" ? 12 : 0), m)}>
          <option value="am">{ar ? "ص" : "AM"}</option>
          <option value="pm">{ar ? "م" : "PM"}</option>
        </Select>
      )}
    </div>
  );
}

/** A date and a time on the company's clock. Value: "YYYY-MM-DDTHH:MM", or "" while either part is empty. */
export function DateTimeInput({ value, onChange, required }: { value: string; onChange: (value: string) => void; required?: boolean }) {
  const [date, setDate] = useState(value?.slice(0, 10) ?? "");
  const [time, setTime] = useState(value?.slice(11, 16) ?? "");

  // a new record loaded into the form
  useEffect(() => {
    if (value) {
      setDate(value.slice(0, 10));
      setTime(value.slice(11, 16));
    }
  }, [value]);

  const update = (d: string, t: string) => {
    setDate(d);
    setTime(t);
    onChange(d && t ? `${d}T${t}` : "");
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <DateInput className="w-44" required={required} value={date} onChange={(v) => update(v, time)} />
      <TimeInput value={time} required={required} onChange={(t) => update(date, t)} />
    </div>
  );
}
