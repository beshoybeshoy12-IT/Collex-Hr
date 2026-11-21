"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ChevronDown, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { KIND_BADGE, treeOrder } from "@/components/organization/structure-tab";
import { employeeService } from "@/services/employees";
import { cn } from "@/lib/utils";
import type { Department, Employee } from "@/types";

/** The picked employees (ids). Picking a unit picks everyone in it and under it. */
export interface TargetSelection {
  ids: Set<string>;
}

export const emptyTargets = (): TargetSelection => ({ ids: new Set() });

export const toTargets = (sel: TargetSelection) => ({ employees: [...sel.ids], departments: [] as string[] });

const NO_UNIT = "";

/** A checkbox that can also show "some picked". */
function TriCheckbox({ state, onChange, label }: { state: "all" | "some" | "none"; onChange: () => void; label: string }) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = state === "some";
  }, [state]);
  return <input ref={ref} type="checkbox" aria-label={label} className="h-4 w-4 shrink-0 accent-violet-600" checked={state === "all"} onChange={onChange} />;
}

/**
 * Pick employees through the organisation tree: tick a sector, directorate or
 * department to add everyone in it (and under it), or open it to add or drop
 * individual employees. A search box finds anyone by name or code.
 */
export function TargetPicker({ value, onChange }: { value: TargetSelection; onChange: (v: TargetSelection) => void }) {
  const t = useTranslations("App");
  const tS = useTranslations("Structure");
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState<Set<string>>(new Set());
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const { data: employees, isLoading } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });

  const units = useMemo(() => treeOrder(departments?.results ?? []), [departments]);
  const people = useMemo(() => employees?.results ?? [], [employees]);

  // direct members of each unit, and everyone in each unit's subtree
  const { direct, below } = useMemo(() => {
    const known = new Set(units.map((u) => u.unit.id));
    const direct = new Map<string, Employee[]>();
    for (const e of people) {
      const key = e.department && known.has(e.department) ? e.department : NO_UNIT;
      direct.set(key, [...(direct.get(key) ?? []), e]);
    }
    const kids = new Map<string, Department[]>();
    for (const { unit } of units) if (unit.parent && known.has(unit.parent)) kids.set(unit.parent, [...(kids.get(unit.parent) ?? []), unit]);
    const below = new Map<string, string[]>();
    const collect = (id: string): string[] => {
      if (below.has(id)) return below.get(id)!;
      const ids = [...(direct.get(id) ?? []).map((e) => e.id), ...(kids.get(id) ?? []).flatMap((k) => collect(k.id))];
      below.set(id, ids);
      return ids;
    };
    units.forEach(({ unit }) => collect(unit.id));
    below.set(NO_UNIT, (direct.get(NO_UNIT) ?? []).map((e) => e.id));
    return { direct, below };
  }, [units, people]);

  const q = search.trim().toLowerCase();
  const matches = useMemo(
    () => (q ? people.filter((e) => `${e.full_name} ${e.employee_code} ${e.department_name ?? ""}`.toLowerCase().includes(q)) : []),
    [people, q]
  );

  const stateOf = (ids: string[]) => {
    const n = ids.filter((id) => value.ids.has(id)).length;
    return n === 0 ? "none" : n === ids.length ? "all" : "some";
  };
  const setMany = (ids: string[], on: boolean) => {
    const next = new Set(value.ids);
    ids.forEach((id) => (on ? next.add(id) : next.delete(id)));
    onChange({ ids: next });
  };
  const toggleOne = (id: string) => setMany([id], !value.ids.has(id));
  const toggleOpen = (id: string) => {
    const next = new Set(open);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setOpen(next);
  };

  const employeeRow = (e: Employee, indent: number, showUnit = false) => (
    <label key={e.id} className="flex cursor-pointer items-center gap-3 rounded-md py-1.5 pe-2 hover:bg-white/[0.04]" style={{ paddingInlineStart: `${indent}rem` }}>
      <input type="checkbox" className="h-4 w-4 shrink-0 accent-violet-600" checked={value.ids.has(e.id)} onChange={() => toggleOne(e.id)} />
      <span className="min-w-0 flex-1 truncate text-sm text-slate-200">{e.full_name}</span>
      <span className="shrink-0 text-xs text-slate-500">
        {e.employee_code}
        {showUnit && e.department_name ? ` · ${e.department_name}` : ""}
      </span>
    </label>
  );

  const unitRow = (id: string, depth: number, name: string, badge?: { text: string; className: string }) => {
    const ids = below.get(id) ?? [];
    const members = direct.get(id) ?? [];
    const isOpen = open.has(id);
    return (
      <div key={id || "no-unit"}>
        <div className="flex items-center gap-2 rounded-md py-1.5 pe-2 hover:bg-white/[0.04]" style={{ paddingInlineStart: `${0.5 + depth * 1.25}rem` }}>
          <TriCheckbox state={ids.length ? stateOf(ids) : "none"} label={name} onChange={() => ids.length && setMany(ids, stateOf(ids) !== "all")} />
          <button
            type="button"
            onClick={() => members.length && toggleOpen(id)}
            className={cn("flex min-w-0 flex-1 items-center gap-2 text-start", members.length ? "cursor-pointer" : "cursor-default")}
          >
            {badge && <span className={cn("shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold", badge.className)}>{badge.text}</span>}
            <span className="min-w-0 flex-1 truncate text-sm font-medium text-white">{name}</span>
            <span className="shrink-0 text-xs text-slate-500">{t("employeesInUnit", { count: ids.length })}</span>
            <ChevronDown className={cn("h-4 w-4 shrink-0 text-slate-500 transition-transform", isOpen && "rotate-180", !members.length && "invisible")} />
          </button>
        </div>
        {isOpen && members.map((e) => employeeRow(e, 2.25 + depth * 1.25))}
      </div>
    );
  };

  const unassigned = direct.get(NO_UNIT) ?? [];
  const everyone = people.map((e) => e.id);

  return (
    <div className="space-y-2">
      <div className="relative">
        <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <Input className="ps-9" placeholder={t("searchEmployees")} value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <div className="max-h-72 space-y-0.5 overflow-y-auto rounded-lg border border-white/[0.06] bg-slate-950/40 p-1.5">
        {isLoading ? (
          <p className="py-4 text-center text-sm text-slate-500">…</p>
        ) : q ? (
          matches.length ? matches.map((e) => employeeRow(e, 0.5, true)) : <p className="py-4 text-center text-sm text-slate-500">{t("noMatches")}</p>
        ) : units.length || unassigned.length ? (
          <>
            {units.map(({ unit, depth }) => unitRow(unit.id, depth, unit.name, { text: tS(`kind_${unit.kind}`), className: KIND_BADGE[unit.kind] }))}
            {unassigned.length > 0 && unitRow(NO_UNIT, 0, t("withoutUnit"))}
          </>
        ) : (
          <p className="py-4 text-center text-sm text-slate-500">—</p>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="text-slate-400">{t("selectedEmployees", { count: value.ids.size })}</span>
        <span className="flex gap-3">
          <button type="button" className="text-violet-300 hover:text-violet-200 disabled:opacity-40" disabled={!everyone.length} onClick={() => setMany(everyone, true)}>
            {t("selectAll")}
          </button>
          <button type="button" className="text-slate-400 hover:text-slate-200 disabled:opacity-40" disabled={!value.ids.size} onClick={() => onChange(emptyTargets())}>
            {t("selectNone")}
          </button>
        </span>
      </div>
      <p className="text-xs text-slate-500">{t("pickerHint")}</p>
    </div>
  );
}

/** Tick whole units (sector / directorate / department); each one takes in everything under it. */
export function UnitChecklist({ value, onChange }: { value: Set<string>; onChange: (v: Set<string>) => void }) {
  const t = useTranslations("App");
  const tS = useTranslations("Structure");
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const all = useMemo(() => departments?.results ?? [], [departments]);
  const units = useMemo(() => treeOrder(all), [all]);

  // active employees in each unit and everything under it
  const total = useMemo(() => {
    const kids = new Map<string, Department[]>();
    for (const d of all) if (d.parent) kids.set(d.parent, [...(kids.get(d.parent) ?? []), d]);
    const out = new Map<string, number>();
    const sum = (d: Department): number => {
      if (!out.has(d.id)) out.set(d.id, d.employee_count + (kids.get(d.id) ?? []).reduce((n, k) => n + sum(k), 0));
      return out.get(d.id)!;
    };
    all.forEach(sum);
    return out;
  }, [all]);
  const byId = useMemo(() => new Map(all.map((d) => [d.id, d])), [all]);
  const coveredByParent = (d: Department) => {
    for (let p = d.parent ? byId.get(d.parent) : undefined; p; p = p.parent ? byId.get(p.parent) : undefined) if (value.has(p.id)) return true;
    return false;
  };
  const toggle = (id: string) => {
    const next = new Set(value);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange(next);
  };

  return (
    <div className="max-h-64 space-y-0.5 overflow-y-auto rounded-lg border border-white/[0.06] bg-slate-950/40 p-1.5">
      {units.length ? (
        units.map(({ unit, depth }) => {
          const inherited = coveredByParent(unit);
          return (
            <label
              key={unit.id}
              className={cn("flex items-center gap-2 rounded-md py-1.5 pe-2 hover:bg-white/[0.04]", inherited ? "cursor-default" : "cursor-pointer")}
              style={{ paddingInlineStart: `${0.5 + depth * 1.25}rem` }}
            >
              <input type="checkbox" className="h-4 w-4 shrink-0 accent-violet-600" disabled={inherited} checked={inherited || value.has(unit.id)} onChange={() => toggle(unit.id)} />
              <span className={cn("shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold", KIND_BADGE[unit.kind])}>{tS(`kind_${unit.kind}`)}</span>
              <span className="min-w-0 flex-1 truncate text-sm text-white">{unit.name}</span>
              <span className="shrink-0 text-xs text-slate-500">{t("employeesInUnit", { count: total.get(unit.id) ?? 0 })}</span>
            </label>
          );
        })
      ) : (
        <p className="py-4 text-center text-sm text-slate-500">—</p>
      )}
    </div>
  );
}

/** Tick individual employees, with a search by name or code. */
export function EmployeeChecklist({ value, onChange }: { value: Set<string>; onChange: (v: Set<string>) => void }) {
  const t = useTranslations("App");
  const [search, setSearch] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });
  const q = search.trim().toLowerCase();
  const rows = (data?.results ?? []).filter((e) => !q || `${e.full_name} ${e.employee_code} ${e.department_name ?? ""}`.toLowerCase().includes(q));
  const toggle = (id: string) => {
    const next = new Set(value);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange(next);
  };

  return (
    <div className="space-y-2">
      <div className="relative">
        <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <Input className="ps-9" placeholder={t("searchEmployees")} value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <div className="max-h-64 space-y-0.5 overflow-y-auto rounded-lg border border-white/[0.06] bg-slate-950/40 p-1.5">
        {isLoading ? (
          <p className="py-4 text-center text-sm text-slate-500">…</p>
        ) : rows.length ? (
          rows.map((e) => (
            <label key={e.id} className="flex cursor-pointer items-center gap-3 rounded-md px-2 py-1.5 hover:bg-white/[0.04]">
              <input type="checkbox" className="h-4 w-4 shrink-0 accent-violet-600" checked={value.has(e.id)} onChange={() => toggle(e.id)} />
              <span className="min-w-0 flex-1 truncate text-sm text-slate-200">{e.full_name}</span>
              <span className="shrink-0 text-xs text-slate-500">{e.employee_code}{e.department_name ? ` · ${e.department_name}` : ""}</span>
            </label>
          ))
        ) : (
          <p className="py-4 text-center text-sm text-slate-500">{q ? t("noMatches") : t("noEmployeesYet")}</p>
        )}
      </div>
      <p className="text-xs text-slate-400">{t("selectedEmployees", { count: value.size })}</p>
    </div>
  );
}
