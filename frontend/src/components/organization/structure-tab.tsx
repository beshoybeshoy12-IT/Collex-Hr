"use client";

/**
 * The company structure every employee needs, one page each in the sidebar group
 * "Departments & titles": units (a tree), job levels (bands) and job titles. Each page
 * has its own figures, a searchable table, a dialog to add / edit, and deletes the
 * API refuses while something still uses the item.
 */

import { Fragment, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { AlertTriangle, ArrowDown, ArrowLeftRight, ArrowUp, Briefcase, Building2, CheckCircle2, ChevronDown, ChevronsDownUp, ChevronsUpDown, Layers, Network, Pencil, Plus, Search, Trash2, Users } from "lucide-react";
import { UserAvatar } from "@/components/common/user-avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, InfoTip, Select, Textarea } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import apiClient from "@/services/api-client";
import { employeeService } from "@/services/employees";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, CURRENCY, formatNumber } from "@/lib/utils";
import type { Department, DepartmentKind, Designation, JobGrade } from "@/types";

type DeptForm = { name: string; name_en: string; code: string; kind: DepartmentKind; parent: string; head: string; description: string; is_active: boolean };

// sector → directorate → department: a unit sits under a higher kind
const KINDS: DepartmentKind[] = ["SECTOR", "DIRECTORATE", "DEPARTMENT"];
const RANK: Record<DepartmentKind, number> = { SECTOR: 3, DIRECTORATE: 2, DEPARTMENT: 1 };
export const KIND_BADGE: Record<DepartmentKind, string> = {
  SECTOR: "bg-violet-500/15 text-violet-300",
  DIRECTORATE: "bg-sky-500/15 text-sky-300",
  DEPARTMENT: "bg-white/[0.06] text-slate-300",
};

/** The units above `unit`, nearest first. */
export function ancestors(unit: Pick<Department, "parent">, byId: Map<string, Department>): Department[] {
  const out: Department[] = [];
  let next = unit.parent ? byId.get(unit.parent) : undefined;
  while (next && !out.includes(next) && out.length < 20) {
    out.push(next);
    next = next.parent ? byId.get(next.parent) : undefined;
  }
  return out;
}

/** Units in tree order (each followed by the ones under it), with their depth. */
export function treeOrder(units: Department[]): { unit: Department; depth: number }[] {
  const ids = new Set(units.map((u) => u.id));
  const children = new Map<string, Department[]>();
  for (const u of units) {
    const key = u.parent && ids.has(u.parent) ? u.parent : "";
    children.set(key, [...(children.get(key) ?? []), u]);
  }
  const sort = (list: Department[]) => [...list].sort((a, b) => RANK[b.kind] - RANK[a.kind] || a.name.localeCompare(b.name));
  const out: { unit: Department; depth: number }[] = [];
  const walk = (key: string, depth: number) => {
    for (const u of sort(children.get(key) ?? [])) {
      if (out.some((o) => o.unit.id === u.id)) continue;
      out.push({ unit: u, depth });
      walk(u.id, depth + 1);
    }
  };
  walk("", 0);
  return out;
}
type TitleForm = { title: string; title_en: string; grade: string; description: string; responsibilities: string; qualifications: string };

/** Job titles grouped under their level (highest first, as the API orders them); untitled levels last. */
export function TitleOptions({ designations }: { designations: Designation[] }) {
  const t = useTranslations("Structure");
  const groups: { level: string; items: Designation[] }[] = [];
  for (const d of [...designations.filter((x) => x.grade), ...designations.filter((x) => !x.grade)]) {
    const level = d.grade_name ?? t("noGrade");
    const last = groups[groups.length - 1];
    if (last && last.level === level) last.items.push(d);
    else groups.push({ level, items: [d] });
  }
  return <>{groups.map((g) => (
    <optgroup key={g.level} label={g.level}>
      {g.items.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
    </optgroup>
  ))}</>;
}

/** Under a title picker: its level and pay band, its job description behind a "!", and a note when that is incomplete. */
export function TitleSummary({ designation }: { designation?: Designation }) {
  const t = useTranslations("Structure");
  if (!designation) return null;
  const band = payBand(designation.grade_salary_min, designation.grade_salary_max);
  const jd = [
    designation.responsibilities?.trim() && `${t("responsibilities")}: ${designation.responsibilities.trim()}`,
    designation.qualifications?.trim() && `${t("qualifications")}: ${designation.qualifications.trim()}`,
  ].filter(Boolean).join("\n\n");
  return (
    <span className="block space-y-0.5 text-xs">
      <span className="flex flex-wrap items-center gap-1 text-slate-400">
        {t("level")}: {designation.grade_name ?? t("noGrade")}
        {band && <> · {t("payBand")}: <bdi dir="ltr">{band}</bdi></>}
        {jd && <InfoTip text={jd} />}
      </span>
      {!jd && <span className="block text-amber-400">{t("jdMissingHint")}</span>}
    </span>
  );
}

/** "5,000 – 9,000 EGP" (either end may be open); "" when the level has no band. */
export function payBand(min?: string | null, max?: string | null) {
  if (!min && !max) return "";
  return `${min ? formatNumber(min) : "…"} – ${max ? formatNumber(max) : "…"} ${CURRENCY}`;
}

function useStructure() {
  const departments = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const designations = useQuery({ queryKey: ["designations"], queryFn: employeeService.getDesignations });
  const grades = useQuery({ queryKey: ["grades"], queryFn: employeeService.getGrades });
  return { departments: departments.data?.results ?? [], designations: designations.data?.results ?? [], grades: grades.data ?? [],
    loading: departments.isLoading || designations.isLoading || grades.isLoading };
}

function Stat({ icon: Icon, label, value, tone = "violet" }: { icon: typeof Users; label: string; value: number; tone?: "violet" | "sky" | "emerald" | "amber" }) {
  const tones = {
    violet: "bg-violet-500/10 text-violet-400",
    sky: "bg-sky-500/10 text-sky-400",
    emerald: "bg-emerald-500/10 text-emerald-400",
    amber: "bg-amber-500/10 text-amber-400",
  };
  return (
    <div className="flex items-center gap-3 rounded-xl border border-white/[0.06] bg-slate-900/50 px-4 py-3">
      <div className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-lg", tones[tone])}>
        <Icon className="h-5 w-5" />
      </div>
      <div className="min-w-0">
        <p className="text-xl font-bold leading-tight text-white">{value}</p>
        <p className="truncate text-xs text-slate-500">{label}</p>
      </div>
    </div>
  );
}

/** A plain client-side table (the lists are small: no paging). */
function Table({ head, children, empty }: { head: React.ReactNode[]; children: React.ReactNode; empty?: React.ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-white/[0.06] bg-slate-900/50">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-white/[0.06]">
            {head.map((h, i) => (
              <th key={i} className="h-11 whitespace-nowrap px-4 text-start text-xs font-semibold text-slate-400"><span className="inline-flex items-center gap-1">{h}</span></th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
      {empty}
    </div>
  );
}

function Empty({ icon: Icon, text, action }: { icon: typeof Users; text: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 py-12 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-white/[0.04]">
        <Icon className="h-6 w-6 text-slate-500" />
      </div>
      <p className="text-sm text-slate-500">{text}</p>
      {action}
    </div>
  );
}

/** A small figure with its caption (grade cards). */
function Metric({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] text-slate-500">{label}</p>
      <div className="mt-0.5 whitespace-nowrap text-sm tabular-nums text-slate-200">{children}</div>
    </div>
  );
}

/** Delete a unit / title / level; the API refuses while something still uses it. */
function useRemove(setError: (e: string | null) => void) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ kind, id }: { kind: "departments" | "designations" | "grades"; id: string }) =>
      apiClient.delete(`/employees/${kind}/${id}/`),
    onSuccess: (_, v) => {
      setError(null);
      qc.invalidateQueries({ queryKey: [v.kind] });
      if (v.kind === "designations") qc.invalidateQueries({ queryKey: ["employees"] });
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
}

/** One structure page: its own figures on top, then the list with search and "add". */
function Panel({ stats, error, search, onSearch, placeholder, add, children }: {
  stats: React.ReactNode; error: string | null; search: string; onSearch: (v: string) => void;
  placeholder: string; add: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">{stats}</div>
      <FormError message={error} />
      <Card>
        <CardContent className="space-y-4 p-4 sm:p-5">
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative min-w-48 flex-1">
              <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <Input className="ps-9" placeholder={placeholder} value={search} onChange={(e) => onSearch(e.target.value)} />
            </div>
            {add}
          </div>
          {children}
        </CardContent>
      </Card>
    </div>
  );
}

/** Sectors, directorates and departments as a tree. */
export function UnitsPanel() {
  const t = useTranslations("Structure");
  const tApp = useTranslations("App");
  const { departments, loading } = useStructure();
  const [search, setSearch] = useState("");
  const [editDept, setEditDept] = useState<Department | "new" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const remove = useRemove(setError);

  const q = search.trim().toLowerCase();
  const byId = useMemo(() => new Map(departments.map((d) => [d.id, d])), [departments]);
  const childrenOf = useMemo(() => {
    const map = new Map<string, Department[]>();
    for (const d of departments) if (d.parent && byId.has(d.parent)) map.set(d.parent, [...(map.get(d.parent) ?? []), d]);
    return map;
  }, [departments, byId]);
  // headcount of a unit together with every unit below it
  const totals = useMemo(() => {
    const memo = new Map<string, number>();
    const total = (d: Department, path: Set<string>): number => {
      if (memo.has(d.id)) return memo.get(d.id)!;
      if (path.has(d.id)) return 0;
      path.add(d.id);
      const n = (d.employee_count ?? 0) + (childrenOf.get(d.id) ?? []).reduce((sum, c) => sum + total(c, path), 0);
      memo.set(d.id, n);
      return n;
    };
    for (const d of departments) total(d, new Set());
    return memo;
  }, [departments, childrenOf]);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const toggleUnit = (id: string) => setCollapsed((c) => {
    const next = new Set(c);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });
  const branches = departments.filter((d) => childrenOf.has(d.id)).map((d) => d.id);
  const rows = useMemo(
    () => (q
      // a search lists the matches flat, each with the path above it
      ? departments.filter((d) => `${d.name} ${d.name_base ?? ""} ${d.name_en ?? ""} ${d.code} ${d.head_name ?? ""}`.toLowerCase().includes(q)).map((unit) => ({ unit, depth: 0 }))
      : treeOrder(departments).filter(({ unit }) => !ancestors(unit, byId).some((a) => collapsed.has(a.id)))),
    [departments, q, byId, collapsed]
  );
  const count = (kind: DepartmentKind) => departments.filter((d) => d.kind === kind).length;
  const employees = departments.reduce((n, d) => n + (d.employee_count ?? 0), 0);
  const noHead = departments.filter((d) => d.is_active && !d.head).length;

  return (
    <>
      <Panel
        error={error} search={search} onSearch={setSearch} placeholder={t("searchDepartments")}
        add={<Button onClick={() => setEditDept("new")}><Plus className="h-4 w-4" /> {t("addDepartment")}</Button>}
        stats={<>
          <Stat icon={Building2} label={t("statSectors")} value={count("SECTOR")} />
          <Stat icon={Network} label={t("statDirectorates")} value={count("DIRECTORATE")} tone="sky" />
          <Stat icon={Layers} label={t("statDepartments")} value={count("DEPARTMENT")} tone="emerald" />
          <Stat icon={noHead ? AlertTriangle : Users} label={noHead ? t("withoutManager") : t("employees")} value={noHead || employees} tone={noHead ? "amber" : "violet"} />
        </>}
      >
        {!q && branches.length > 0 && (
          <div className="-mt-1 flex justify-end">
            <Button type="button" size="sm" variant="ghost" onClick={() => setCollapsed(collapsed.size ? new Set() : new Set(branches))}>
              {collapsed.size ? <ChevronsUpDown className="h-4 w-4" /> : <ChevronsDownUp className="h-4 w-4" />}
              {collapsed.size ? t("expandAll") : t("collapseAll")}
            </Button>
          </div>
        )}
        <Table
          head={[
            t("department"),
            t("unitHead"),
            <>{t("directEmployees")}<InfoTip text={t("directEmployeesInfo")} /></>,
            <>{t("totalEmployees")}<InfoTip text={t("totalEmployeesInfo")} /></>,
            t("subUnits"),
            tApp("status"),
            "",
          ]}
          empty={!loading && rows.length === 0 && (
            <Empty icon={Building2} text={q ? t("noMatch") : t("noDepartments")}
              action={!q && <Button size="sm" onClick={() => setEditDept("new")}><Plus className="h-4 w-4" /> {t("addDepartment")}</Button>} />
          )}
        >
          {rows.map(({ unit: d, depth }) => {
            const kids = childrenOf.get(d.id) ?? [];
            const closed = collapsed.has(d.id);
            const path = q ? ancestors(d, byId).reverse() : [];
            return (
              <tr key={d.id} onClick={kids.length > 0 && !q ? () => toggleUnit(d.id) : undefined}
                className={cn("border-b border-white/[0.03] text-slate-300 transition-colors last:border-0 hover:bg-white/[0.02]", !d.is_active && "opacity-60", kids.length > 0 && !q && "cursor-pointer select-none")}>
                <td className="px-4 py-3">
                  <div className="flex items-start gap-1.5" style={{ paddingInlineStart: `${depth * 1.75}rem` }}>
                    {kids.length > 0 && !q ? (
                      <button type="button" onClick={(e) => { e.stopPropagation(); toggleUnit(d.id); }} aria-expanded={!closed}
                        aria-label={closed ? t("expand") : t("collapse")}
                        className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-slate-400 hover:bg-white/[0.06] hover:text-white">
                        <ChevronDown className={cn("h-4 w-4 transition-transform", closed && "-rotate-90 rtl:rotate-90")} />
                      </button>
                    ) : (
                      <span className="h-6 w-6 shrink-0" />
                    )}
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={cn("rounded px-1.5 py-0.5 text-[10px] font-semibold", KIND_BADGE[d.kind])}>{t(`kind_${d.kind}`)}</span>
                        <span className="font-medium text-white">{d.name}</span>
                        <span className="rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-slate-400" dir="ltr">{d.code}</span>
                      </div>
                      {path.length > 0 && <p className="mt-0.5 text-xs text-slate-500">{path.map((a) => a.name).join(" › ")}</p>}
                      {d.description && <p className="mt-0.5 line-clamp-1 max-w-80 text-xs text-slate-500">{d.description}</p>}
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3">
                  {d.head_name ? (
                    <span className="flex items-center gap-2 whitespace-nowrap">
                      <UserAvatar name={d.head_name} className="h-7 w-7 text-[10px]" /> {d.head_name}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 whitespace-nowrap text-xs text-amber-400"><AlertTriangle className="h-3.5 w-3.5" /> {t("needsHead")}</span>
                  )}
                </td>
                <td className="px-4 py-3 tabular-nums">{d.employee_count ?? 0}</td>
                <td className="px-4 py-3 font-medium tabular-nums text-white">{totals.get(d.id) ?? 0}</td>
                <td className="px-4 py-3 tabular-nums text-slate-400">{kids.length || "—"}</td>
                <td className="px-4 py-3">
                  <Badge variant={d.is_active ? "success" : "neutral"}>{d.is_active ? t("active") : t("inactive")}</Badge>
                </td>
                <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                  <RowActions
                    onEdit={() => setEditDept(d)}
                    onDelete={() => window.confirm(`${t("confirmDelete")}\n${d.name}`) && remove.mutate({ kind: "departments", id: d.id })}
                    deleteHint={d.employee_count ? t("inUse") : kids.length ? t("hasSubUnits") : undefined}
                  />
                </td>
              </tr>
            );
          })}
        </Table>
      </Panel>
      {editDept && <DepartmentDialog department={editDept === "new" ? null : editDept} departments={departments} onClose={() => setEditDept(null)} />}
    </>
  );
}

/**
 * Job grades and their jobs on one page: each grade is a card (highest first) that opens
 * on its jobs, with "add a job in this grade" at the bottom; jobs without a grade last.
 */
export function JobsPanel() {
  const t = useTranslations("Structure");
  const qc = useQueryClient();
  const { designations, grades, loading } = useStructure();
  const [search, setSearch] = useState("");
  const [editGrade, setEditGrade] = useState<JobGrade | "new" | null>(null);
  const [editJob, setEditJob] = useState<{ job: Designation | null; grade?: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [opened, setOpened] = useState<Set<string>>(new Set());
  const remove = useRemove(setError);
  const regrade = useMutation({
    mutationFn: ({ id, grade }: { id: string; grade: string | null }) =>
      apiClient.patch(`/employees/designations/${id}/`, { grade: grade === "__none__" ? null : grade }),
    onSuccess: (_, v) => {
      setError(null);
      // show where the job went
      if (v.grade && v.grade !== "__none__") setOpened((o) => new Set(o).add(v.grade!));
      qc.invalidateQueries({ queryKey: ["designations"] });
      qc.invalidateQueries({ queryKey: ["grades"] });
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const move = useMutation({
    mutationFn: ({ id, direction }: { id: string; direction: "up" | "down" }) => employeeService.moveGrade(id, direction),
    onSuccess: (list) => { qc.setQueryData(["grades"], list); qc.invalidateQueries({ queryKey: ["designations"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  const q = search.trim().toLowerCase();
  const complete = (d: Designation) => Boolean(d.responsibilities?.trim() && d.qualifications?.trim());
  const NONE = "__none__";
  // every grade with its jobs (a search keeps the grades that match, or hold a matching job)
  const sections = useMemo(() => {
    const list = [
      ...grades.map((g) => ({ id: g.id, grade: g as JobGrade | null, jobs: designations.filter((d) => d.grade === g.id) })),
      { id: NONE, grade: null, jobs: designations.filter((d) => !d.grade) },
    ].filter((s) => s.grade || s.jobs.length);
    if (!q) return list;
    const jobMatches = (d: Designation) => `${d.title} ${d.title_base ?? ""} ${d.title_en ?? ""} ${d.description}`.toLowerCase().includes(q);
    return list
      .map((s) => {
        const gradeHit = s.grade && `${s.grade.name} ${s.grade.name_base ?? ""} ${s.grade.name_en ?? ""} ${s.grade.description}`.toLowerCase().includes(q);
        return { ...s, jobs: gradeHit ? s.jobs : s.jobs.filter(jobMatches), hit: gradeHit };
      })
      .filter((s) => s.hit || s.jobs.length);
  }, [grades, designations, q]);
  const isOpen = (id: string) => (q ? true : opened.has(id));
  const toggle = (id: string) => setOpened((o) => {
    const next = new Set(o);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });
  const allIds = sections.map((s) => s.id);
  const done = designations.filter(complete).length;
  const ungraded = designations.filter((d) => !d.grade).length;

  return (
    <>
      <Panel
        error={error} search={search} onSearch={setSearch} placeholder={t("searchJobsAndGrades")}
        add={<>
          {!q && sections.length > 0 && (
            <Button type="button" variant="ghost" onClick={() => setOpened(opened.size ? new Set() : new Set(allIds))}>
              {opened.size ? <ChevronsDownUp className="h-4 w-4" /> : <ChevronsUpDown className="h-4 w-4" />}
              {opened.size ? t("collapseAll") : t("expandAll")}
            </Button>
          )}
          <Button onClick={() => setEditGrade("new")}><Plus className="h-4 w-4" /> {t("addGrade")}</Button>
        </>}
        stats={<>
          <Stat icon={Layers} label={t("grades")} value={grades.length} />
          <Stat icon={Briefcase} label={t("titles")} value={designations.length} tone="sky" />
          <Stat icon={CheckCircle2} label={t("statJdComplete")} value={done} tone="emerald" />
          <Stat icon={AlertTriangle} label={t("statUngradedTitles")} value={ungraded} tone="amber" />
        </>}
      >
        {!loading && sections.length === 0 && (
          <Empty icon={Layers} text={q ? t("noMatch") : t("noGrades")}
            action={!q && <Button size="sm" onClick={() => setEditGrade("new")}><Plus className="h-4 w-4" /> {t("addGrade")}</Button>} />
        )}
        <div className="space-y-3">
          {sections.map((s) => {
            const g = s.grade;
            const open = isOpen(s.id);
            const people = s.jobs.reduce((n, d) => n + (d.employee_count ?? 0), 0);
            const ready = s.jobs.filter(complete).length;
            const band = g ? payBand(g.salary_min, g.salary_max) : "";
            const gradeIndex = g ? grades.findIndex((x) => x.id === g.id) : -1;
            return (
              <div key={s.id} className={cn("overflow-hidden rounded-xl border", g ? "border-white/[0.06] bg-slate-900/40" : "border-amber-500/30 bg-amber-500/[0.04]")}>
                {/* the grade: a click opens / closes its jobs; the figures sit in fixed columns so every card lines up */}
                <div role="button" tabIndex={0} aria-expanded={open} onClick={() => toggle(s.id)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(s.id); } }}
                  className="grid cursor-pointer select-none grid-cols-[1.25rem_minmax(0,1fr)_auto] items-center gap-x-4 gap-y-3 px-4 py-3.5 transition-colors hover:bg-white/[0.02] lg:grid-cols-[1.25rem_minmax(0,1fr)_12.5rem_6.5rem_5.5rem_9rem_9.5rem]">
                  <ChevronDown className={cn("h-4 w-4 text-slate-500 transition-transform", !open && "-rotate-90 rtl:rotate-90")} />
                  <div className="min-w-0">
                    <p className={cn("truncate font-semibold", g ? "text-white" : "text-amber-300")}>{g ? g.name : t("ungradedJobs")}</p>
                    <p className="line-clamp-1 text-xs text-slate-500">{g ? g.description || "—" : t("ungradedJobsHint")}</p>
                  </div>
                  <div className="flex items-center justify-end gap-0.5 lg:order-last" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
                    {g && <>
                      {!q && <>
                        <Button variant="ghost" size="icon" className="h-8 w-8" aria-label={t("moveUp")} title={t("moveUp")}
                          disabled={gradeIndex === 0 || move.isPending} onClick={() => move.mutate({ id: g.id, direction: "up" })}><ArrowUp className="h-4 w-4" /></Button>
                        <Button variant="ghost" size="icon" className="h-8 w-8" aria-label={t("moveDown")} title={t("moveDown")}
                          disabled={gradeIndex === grades.length - 1 || move.isPending} onClick={() => move.mutate({ id: g.id, direction: "down" })}><ArrowDown className="h-4 w-4" /></Button>
                      </>}
                      <RowActions
                        onEdit={() => setEditGrade(g)}
                        onDelete={() => window.confirm(`${t("confirmDelete")}\n${g.name}`) && remove.mutate({ kind: "grades", id: g.id })}
                        deleteHint={s.jobs.length || g.designation_count ? t("gradeInUse") : undefined}
                      />
                    </>}
                  </div>
                  {/* the figures: their own row on small screens, columns on large ones */}
                  <div className="col-span-full grid grid-cols-2 gap-3 sm:grid-cols-4 lg:contents">
                    <Metric label={t("payBand")}>
                      {!g ? <span className="text-slate-500">—</span>
                        : band ? <bdi dir="ltr">{band}</bdi> : <span className="text-xs text-slate-500">{t("noPayBand")}</span>}
                    </Metric>
                    <Metric label={t("titles")}>
                      <span className="inline-flex items-center gap-1.5"><Briefcase className="h-3.5 w-3.5 text-slate-500" /> {s.jobs.length}</span>
                    </Metric>
                    <Metric label={t("employees")}>
                      <span className="inline-flex items-center gap-1.5"><Users className="h-3.5 w-3.5 text-slate-500" /> {people}</span>
                    </Metric>
                    <Metric label={t("jobDescription")}>
                      {s.jobs.length ? (
                        <span className="flex items-center gap-2">
                          <span className="h-1.5 w-full max-w-20 overflow-hidden rounded-full bg-white/[0.08]">
                            <span className={cn("block h-full rounded-full", ready === s.jobs.length ? "bg-emerald-500" : "bg-amber-500")}
                              style={{ width: `${(ready / s.jobs.length) * 100}%` }} />
                          </span>
                          <span className={cn("text-xs", ready === s.jobs.length ? "text-emerald-300" : "text-amber-300")}>{ready}/{s.jobs.length}</span>
                        </span>
                      ) : <span className="text-slate-500">—</span>}
                    </Metric>
                  </div>
                </div>

                {open && (
                  <div className="border-t border-white/[0.06]">
                    {s.jobs.map((d) => (
                      <div key={d.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-white/[0.03] py-2.5 pe-4 ps-12 last:border-0 hover:bg-white/[0.02]">
                        <div className="min-w-0 flex-1">
                          <p className="flex items-center gap-2 text-sm font-medium text-slate-100"><Briefcase className="h-3.5 w-3.5 shrink-0 text-violet-400" /> {d.title}</p>
                          {d.description && <p className="line-clamp-1 ps-5 text-xs text-slate-500">{d.description}</p>}
                        </div>
                        <span className="inline-flex items-center gap-1 whitespace-nowrap text-xs text-slate-400"><Users className="h-3.5 w-3.5" /> {t("employeesCount", { n: d.employee_count ?? 0 })}</span>
                        {complete(d) ? <Badge variant="success">{t("jdComplete")}</Badge> : (
                          <span className="inline-flex items-center gap-2">
                            <Badge variant="warning">{t("jdMissing")}</Badge>
                            <span className="whitespace-nowrap text-[11px] text-slate-500">
                              {t("jdNeeds", { what: [!d.responsibilities?.trim() && t("responsibilities"), !d.qualifications?.trim() && t("qualifications")].filter(Boolean).join(t("and")) })}
                            </span>
                          </span>
                        )}
                        {/* move the job to another grade in one step (its holders follow it) */}
                        <label className="relative inline-flex items-center" title={t("moveToGrade")}>
                          <ArrowLeftRight className="pointer-events-none absolute start-2.5 z-10 h-3.5 w-3.5 text-violet-400" />
                          <ChevronDown className="pointer-events-none absolute end-2 z-10 h-3.5 w-3.5 text-violet-400" />
                          <select value="" aria-label={t("moveToGrade")} disabled={regrade.isPending}
                            onChange={(e) => {
                              const target = grades.find((x) => x.id === e.target.value);
                              const to = e.target.value || null;
                              const name = target?.name ?? t("noGrade");
                              if (d.employee_count && !window.confirm(t("moveToGradeConfirm", { job: d.title, grade: name, n: d.employee_count }))) return;
                              regrade.mutate({ id: d.id, grade: to });
                            }}
                            className={cn(
                              "h-8 cursor-pointer appearance-none rounded-lg border border-violet-500/30 bg-violet-500/10 pe-7 ps-8 text-xs font-medium text-violet-300",
                              "transition-colors hover:border-violet-500/60 hover:bg-violet-500/15 focus:outline-none focus:ring-2 focus:ring-violet-500/50 disabled:opacity-50",
                              // the open list follows the theme (same as the form selects)
                              "[&_option]:bg-slate-900 [&_option]:text-white [&_option:disabled]:text-slate-500",
                            )}>
                            <option value="" disabled>{t("moveToGrade")}</option>
                            {grades.filter((x) => x.id !== d.grade).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
                            {d.grade && <option value="__none__">{t("noGrade")}</option>}
                          </select>
                        </label>
                        <RowActions
                          onEdit={() => setEditJob({ job: d })}
                          onDelete={() => window.confirm(d.employee_count
                            ? t("deleteJobConfirm", { job: d.title, n: d.employee_count })
                            : `${t("confirmDelete")}\n${d.title}`) && remove.mutate({ kind: "designations", id: d.id })}
                        />
                      </div>
                    ))}
                    {s.jobs.length === 0 && <p className="py-3 pe-4 ps-12 text-xs text-slate-500">{t("gradeNoJobs")}</p>}
                    {g && (
                      <button type="button" onClick={() => setEditJob({ job: null, grade: g.id })}
                        className="flex w-full items-center gap-2 border-t border-white/[0.03] py-2.5 pe-4 ps-12 text-start text-sm text-violet-300 transition-colors hover:bg-violet-500/[0.06]">
                        <Plus className="h-4 w-4" /> {t("addJobIn", { grade: g.name })}
                      </button>
                    )}
                  </div>
                )}
              </div>
            );
          })}
          {/* jobs can also be added before there are grades */}
          {!q && grades.length === 0 && designations.length === 0 && !loading && (
            <Button variant="outline" onClick={() => setEditJob({ job: null })}><Plus className="h-4 w-4" /> {t("addTitle")}</Button>
          )}
        </div>
        {grades.length > 1 && <p className="text-xs text-slate-500">{t("gradesHelp")}</p>}
      </Panel>
      {editGrade && <GradeDialog grade={editGrade === "new" ? null : editGrade} onClose={() => setEditGrade(null)} />}
      {editJob && <TitleDialog designation={editJob.job} defaultGrade={editJob.grade} grades={grades} onClose={() => setEditJob(null)} />}
    </>
  );
}

function RowActions({ onEdit, onDelete, deleteHint }: { onEdit: () => void; onDelete: () => void; deleteHint?: string }) {
  const tApp = useTranslations("App");
  const t = useTranslations("Structure");
  return (
    <div className="flex justify-end gap-1">
      <Button size="icon" variant="ghost" className="h-8 w-8" title={tApp("edit")} aria-label={tApp("edit")} onClick={onEdit}>
        <Pencil className="h-4 w-4" />
      </Button>
      <Button size="icon" variant="ghost" className="h-8 w-8 hover:text-red-400 disabled:opacity-30" title={deleteHint ?? t("delete")}
        aria-label={t("delete")} disabled={Boolean(deleteHint)} onClick={onDelete}>
        <Trash2 className="h-4 w-4" />
      </Button>
    </div>
  );
}

function DepartmentDialog({ department, departments, onClose }: { department: Department | null; departments: Department[]; onClose: () => void }) {
  const t = useTranslations("Structure");
  const tApp = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState<DeptForm>({
    name: department?.name_base ?? department?.name ?? "", name_en: department?.name_en ?? "", code: department?.code ?? "", kind: department?.kind ?? "DEPARTMENT",
    parent: department?.parent ?? "", head: department?.head ?? "", description: department?.description ?? "",
    is_active: department?.is_active ?? true,
  });
  const byId = useMemo(() => new Map(departments.map((d) => [d.id, d])), [departments]);
  // a unit can sit only under a higher kind, and never under itself or something below it
  const parents = departments.filter(
    (d) => d.id !== department?.id && RANK[d.kind] > RANK[form.kind] && !(department && ancestors(d, byId).some((a) => a.id === department.id))
  );
  const above = ancestors({ parent: form.parent || null }, byId);
  const [error, setError] = useState<string | null>(null);
  const set = <K extends keyof DeptForm>(k: K, v: DeptForm[K]) => setForm((f) => ({ ...f, [k]: v }));
  const { data: people } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });

  const save = useMutation({
    mutationFn: () => {
      const payload = { ...form, parent: form.parent || null, head: form.head || null };
      return department
        ? apiClient.patch(`/employees/departments/${department.id}/`, payload)
        : apiClient.post("/employees/departments/", payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["departments"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={department ? `${tApp("edit")} · ${department.name}` : t("addDepartment")} className="max-w-xl">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label={t("name")} className="sm:col-span-2">
              <Input required autoFocus value={form.name} onChange={(e) => set("name", e.target.value)} placeholder={t("namePlaceholder")} />
            </Field>
            <Field label={t("code")} hint={t("codeHint")} info={t("codeInfo")}>
              <Input required maxLength={20} dir="ltr" className="font-mono uppercase" value={form.code}
                onChange={(e) => set("code", e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, ""))} placeholder="HR" />
            </Field>
            <Field label={t("nameEn")} hint={t("nameEnHint")} className="sm:col-span-3">
              <Input dir="ltr" maxLength={150} value={form.name_en} onChange={(e) => set("name_en", e.target.value)} placeholder="Human Resources" />
            </Field>
          </div>
          <div className={cn("grid gap-4", form.kind !== "SECTOR" && "sm:grid-cols-2")}>
            <Field label={t("kind")} info={t("kindInfo")}>
              <Select value={form.kind} onChange={(e) => {
                const kind = e.target.value as DepartmentKind;
                const parent = byId.get(form.parent);
                // a parent that is no longer higher drops off
                setForm((f) => ({ ...f, kind, parent: parent && RANK[parent.kind] > RANK[kind] ? f.parent : "" }));
              }}>
                {KINDS.map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}
              </Select>
            </Field>
            {/* a sector is always the top of the tree: nothing to pick */}
            {form.kind !== "SECTOR" && (
              <Field label={t(`parent_${form.kind}`)} info={t("parentInfo")}>
                <Select value={form.parent} onChange={(e) => set("parent", e.target.value)}>
                  <option value="">{t(`noParent_${form.kind}`)}</option>
                  {parents.map((d) => <option key={d.id} value={d.id}>{form.kind === "DIRECTORATE" ? d.name : `${t(`kind_${d.kind}`)} · ${d.name}`}</option>)}
                </Select>
              </Field>
            )}
          </div>
          <Field label={t(`head_${form.kind}`)} hint={form.head ? t("managerHint") : t("headMissingHint")}>
            <Select value={form.head} onChange={(e) => set("head", e.target.value)} className={form.head ? undefined : "border-amber-500/50"}>
              <option value="">{t("noManager")}</option>
              {people?.results.map((p) => <option key={p.id} value={p.user}>{p.full_name} · {p.employee_code}</option>)}
            </Select>
          </Field>
          {above.length > 0 && (
            <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3 text-sm">
              <p className="mb-1.5 text-xs font-medium text-slate-500">{t("aboveChain")}</p>
              <ul className="space-y-1">
                {above.map((u) => (
                  <li key={u.id} className="flex flex-wrap items-center gap-x-2 text-slate-300">
                    <span className="text-slate-500">{t(`head_${u.kind}`)}:</span>
                    {u.head_name ?? <span className="text-amber-400">{t("noManager")}</span>}
                    <span className="text-xs text-slate-600">({u.name})</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <Field label={t("description")}>
            <Textarea value={form.description} onChange={(e) => set("description", e.target.value)} />
          </Field>
          {department && (
            <div className={cn("space-y-1 rounded-lg p-3", form.is_active ? "border border-white/[0.06]" : "border border-amber-500/40 bg-amber-500/[0.06]")}>
              <Checkbox label={t("active")} info={t("activeInfo")} checked={form.is_active} onChange={(e) => set("is_active", e.target.checked)} />
              {!form.is_active && <p className="ps-6 text-xs text-amber-400">{t("inactiveWarning")}</p>}
            </div>
          )}
          <div className="flex gap-2">
            <Button type="submit" className="flex-1" disabled={save.isPending}>{tApp("save")}</Button>
            <Button type="button" variant="ghost" onClick={onClose}>{tApp("cancel")}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function TitleDialog({ designation, defaultGrade, grades, onClose }: { designation: Designation | null; defaultGrade?: string; grades: JobGrade[]; onClose: () => void }) {
  const t = useTranslations("Structure");
  const tApp = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState<TitleForm>({
    title: designation?.title_base ?? designation?.title ?? "", title_en: designation?.title_en ?? "",
    responsibilities: designation?.responsibilities ?? "", qualifications: designation?.qualifications ?? "", grade: designation?.grade ?? defaultGrade ?? "", description: designation?.description ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => {
      const payload = { ...form, grade: form.grade || null };
      return designation
        ? apiClient.patch(`/employees/designations/${designation.id}/`, payload)
        : apiClient.post("/employees/designations/", payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["designations"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={designation ? `${tApp("edit")} · ${designation.title}` : t("addTitle")} className="max-w-2xl">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label={t("title")} className="sm:col-span-2">
              <Input required autoFocus value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder={t("titlePlaceholder")} />
            </Field>
            <Field label={t("level")} hint={grades.length ? undefined : t("noGradesYet")}>
              <Select value={form.grade} onChange={(e) => setForm({ ...form, grade: e.target.value })}>
                <option value="">{t("noGrade")}</option>
                {grades.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
              </Select>
            </Field>
            <Field label={t("titleEn")} hint={t("nameEnHint")} className="sm:col-span-3">
              <Input dir="ltr" maxLength={150} value={form.title_en} onChange={(e) => setForm({ ...form, title_en: e.target.value })} placeholder="Accountant" />
            </Field>
          </div>
          <Field label={t("description")} hint={t("titleDescriptionHint")}>
            <Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
          <Field label={t("responsibilities")} info={t("jobDescriptionInfo")}>
            <Textarea rows={4} value={form.responsibilities} placeholder={t("responsibilitiesPlaceholder")}
              onChange={(e) => setForm({ ...form, responsibilities: e.target.value })} />
          </Field>
          <Field label={t("qualifications")} hint={t("jdFieldHint")}>
            <Textarea rows={3} value={form.qualifications} placeholder={t("qualificationsPlaceholder")}
              onChange={(e) => setForm({ ...form, qualifications: e.target.value })} />
          </Field>
          <div className="flex gap-2">
            <Button type="submit" className="flex-1" disabled={save.isPending}>{tApp("save")}</Button>
            <Button type="button" variant="ghost" onClick={onClose}>{tApp("cancel")}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}


function GradeDialog({ grade, onClose }: { grade: JobGrade | null; onClose: () => void }) {
  const t = useTranslations("Structure");
  const tApp = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState({
    name: grade?.name_base ?? grade?.name ?? "", name_en: grade?.name_en ?? "", description: grade?.description ?? "",
    salary_min: grade?.salary_min ?? "", salary_max: grade?.salary_max ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => employeeService.saveGrade({ id: grade?.id, ...form, salary_min: form.salary_min || null, salary_max: form.salary_max || null }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["grades"] });
      qc.invalidateQueries({ queryKey: ["designations"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={grade ? `${tApp("edit")} · ${grade.name}` : t("addGrade")} className="max-w-lg">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setError(null); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("gradeName")}>
            <Input required autoFocus maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder={t("gradePlaceholder")} />
          </Field>
          <Field label={t("nameEn")} hint={t("nameEnHint")}>
            <Input dir="ltr" maxLength={100} value={form.name_en} onChange={(e) => setForm({ ...form, name_en: e.target.value })} placeholder="Top management" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("salaryMin")} info={t("payBandInfo")}>
              <Input type="number" min={0} step="0.01" dir="ltr" value={form.salary_min} onChange={(e) => setForm({ ...form, salary_min: e.target.value })} />
            </Field>
            <Field label={t("salaryMax")}>
              <Input type="number" min={0} step="0.01" dir="ltr" value={form.salary_max} onChange={(e) => setForm({ ...form, salary_max: e.target.value })} />
            </Field>
          </div>
          <Field label={t("description")}>
            <Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
          <div className="flex gap-2">
            <Button type="submit" className="flex-1" disabled={save.isPending}>{tApp("save")}</Button>
            <Button type="button" variant="ghost" onClick={onClose}>{tApp("cancel")}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
