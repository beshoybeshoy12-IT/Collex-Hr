"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import {
  AlertTriangle, BadgeCheck, BarChart3, Building2, CalendarDays, ClipboardList, Clock, Crown, Eye, Fingerprint, KeyRound,
  Lock, Network, Package, Pencil, Plus, Search, ShieldAlert, ShieldCheck, Target, Trash2, UserCheck, UserCog, UserRound,
  Users, UsersRound, Wallet, type LucideIcon,
} from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, FormError, Select } from "@/components/ui/form";
import { usersService } from "@/services/users";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { MODULE_ORDER, actionOf, featureOf, keyOf, moduleOf } from "@/lib/access";
import { cn, formatDate } from "@/lib/utils";
import type { AccessRole, PermissionCatalog, PermissionConflict, PermissionRisk, UserRole } from "@/types";

export const LEVELS: UserRole[] = ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER", "EMPLOYEE"];
export const LEVEL_ICON = { SUPER_ADMIN: Crown, HR_MANAGER: ShieldCheck, DEPT_MANAGER: UserCheck, EMPLOYEE: UserRound };
export const LEVEL_VARIANT = { SUPER_ADMIN: "warning", HR_MANAGER: "default", DEPT_MANAGER: "info", EMPLOYEE: "neutral" } as const;

const SENSITIVE: PermissionRisk[] = ["high", "critical"];

/** Name shown for a role: system roles are labelled by their level. */
export function useRoleName() {
  const t = useTranslations("App");
  return (role: Pick<AccessRole, "name" | "is_system" | "base_role">) =>
    role.is_system ? t("systemRoleName", { level: t(`level_${role.base_role}`) }) : role.name;
}

/** A role is due for review `days` after its last review (or its creation). */
function reviewDue(role: AccessRole, days: number) {
  const since = role.reviewed_at ?? role.created_at;
  return !role.reviewed_at || !since || Date.now() - new Date(since).getTime() > days * 86_400_000;
}

export function RolesTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { user } = useAuth();
  const isSuper = user?.role === "SUPER_ADMIN";
  const [editing, setEditing] = useState<Partial<AccessRole> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { data: roles, isLoading } = useQuery({ queryKey: ["access-roles"], queryFn: usersService.roles });
  const { data: catalog } = useQuery({ queryKey: ["permission-catalog"], queryFn: usersService.catalog });
  const remove = useMutation({
    mutationFn: usersService.deleteRole,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["access-roles"] }),
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const review = useMutation({
    mutationFn: usersService.reviewRole,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["access-roles"] }),
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <SectionHeader icon={KeyRound} title={t("accessLevels")} description={t("accessLevelsHelp")} />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {LEVELS.map((level) => {
          const Icon = LEVEL_ICON[level];
          return (
            <div key={level} className="rounded-2xl border border-white/[0.06] bg-slate-900/40 p-4">
              <div className="mb-2 flex items-center gap-2">
                <Icon className="h-4 w-4 text-violet-400" />
                <p className="font-semibold text-white">{t(`level_${level}`)}</p>
              </div>
              <p className="text-xs leading-relaxed text-slate-400">{t(`levelHelp_${level}`)}</p>
            </div>
          );
        })}
      </div>

      <SectionHeader
        icon={Lock}
        title={t("permissionRoles")}
        description={isSuper ? t("permissionRolesHelp") : t("permissionRolesReadOnly")}
        actions={
          isSuper && (
            <Button onClick={() => setEditing({ name: "", description: "", base_role: "HR_MANAGER", permissions: [] })}>
              <Plus className="h-4 w-4" /> {t("addRole")}
            </Button>
          )
        }
      />
      <FormError message={error} />
      {isLoading || !catalog ? (
        <LoadingRows />
      ) : !roles?.results.length ? (
        <EmptyState message={t("noRoles")} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
          {[...roles.results]
            .sort((a, b) => Number(b.is_system) - Number(a.is_system) || LEVELS.indexOf(a.base_role) - LEVELS.indexOf(b.base_role))
            .map((r) => (
              <RoleCard key={r.id} role={r} catalog={catalog} isSuper={isSuper}
                onOpen={() => setEditing(r)}
                onReview={() => review.mutate(r.id)} reviewing={review.isPending && review.variables === r.id}
                onDelete={() => window.confirm(t("confirmDeleteRole")) && remove.mutate(r.id)} />
            ))}
        </div>
      )}
      {editing && catalog && <RoleDialog value={editing} catalog={catalog} readOnly={!isSuper} onClose={() => setEditing(null)} />}
    </div>
  );
}

function RoleCard({ role: r, catalog, isSuper, onOpen, onReview, reviewing, onDelete }: {
  role: AccessRole; catalog: PermissionCatalog; isSuper: boolean;
  onOpen: () => void; onReview: () => void; reviewing: boolean; onDelete: () => void;
}) {
  const t = useTranslations("App");
  const tp = useTranslations("Perm");
  const roleName = useRoleName();
  const risk = useMemo(() => new Map(catalog.permissions.map((p) => [p.code, p.risk])), [catalog]);
  const sensitive = r.permissions.filter((c) => SENSITIVE.includes(risk.get(c) ?? "low")).length;
  const due = reviewDue(r, catalog.review_days);
  return (
    <Card>
      <CardContent className="flex h-full flex-col gap-3 p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="truncate font-semibold text-white">{roleName(r)}</p>
              {r.is_system && <Badge variant="neutral">{t("systemRole")}</Badge>}
            </div>
            <p className="mt-1 text-xs text-slate-400">{r.is_system ? t("systemRoleHelp") : r.description || "—"}</p>
          </div>
          <span className="flex shrink-0 items-center gap-1 rounded-full bg-white/[0.05] px-2.5 py-1 text-xs text-slate-300">
            <Users className="h-3.5 w-3.5" /> {r.user_count}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={LEVEL_VARIANT[r.base_role]}>{t(`level_${r.base_role}`)}</Badge>
          <span className="text-xs text-slate-500">{t("permissionCount", { count: r.permissions.length })}</span>
          {sensitive > 0 && (
            <span className="inline-flex items-center gap-1 text-xs text-red-400"><ShieldAlert className="h-3.5 w-3.5" /> {t("sensitiveCount", { count: sensitive })}</span>
          )}
          {!!r.conflicts?.length && (
            // just a sign on the card; what clashes shows on hover (or focus / tap)
            <span className="group relative inline-flex">
              <button type="button" aria-label={t("conflictCount", { count: r.conflicts.length })}
                className="inline-flex h-6 w-6 items-center justify-center rounded-full text-amber-400 transition-colors hover:bg-amber-500/15 focus-visible:bg-amber-500/15 focus-visible:outline-none">
                <AlertTriangle className="h-3.5 w-3.5" />
              </button>
              <span role="tooltip"
                className="pointer-events-none invisible absolute start-0 top-full z-30 mt-1.5 w-72 rounded-xl border border-amber-500/30 bg-slate-900 p-3 text-xs leading-relaxed text-slate-200 opacity-0 shadow-xl transition-opacity group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100">
                <span className="mb-1 flex items-center gap-1.5 font-semibold text-amber-300">
                  <AlertTriangle className="h-3.5 w-3.5" /> {t("conflictCount", { count: r.conflicts.length })}
                </span>
                {r.conflicts.map((c) => <span key={c.key} className="mt-1 block">{tp(`conflict_${c.key}`)}</span>)}
                <span className="mt-2 block text-[11px] text-slate-400">{t("conflictTip")}</span>
              </span>
            </span>
          )}
        </div>
        <PermissionSummary codes={r.permissions} />
        <p className={cn("flex items-center gap-1.5 text-xs", due ? "text-amber-300" : "text-emerald-300")}>
          <BadgeCheck className="h-3.5 w-3.5 shrink-0" />
          {r.reviewed_at
            ? t("reviewedOn", { date: formatDate(r.reviewed_at), name: r.reviewed_by_name ?? "—" })
            : t("neverReviewed")}
          {due && <Badge variant="warning" className="ms-1">{t("reviewDue")}</Badge>}
        </p>
        <div className="mt-auto flex flex-wrap items-center gap-1 border-t border-white/[0.06] pt-3">
          <Button variant="ghost" size="sm" onClick={onOpen}>
            {isSuper ? <Pencil className="h-4 w-4" /> : <Eye className="h-4 w-4" />} {isSuper ? t("edit") : t("view")}
          </Button>
          {isSuper && (
            <Button variant="ghost" size="sm" disabled={reviewing} onClick={onReview} title={t("confirmReviewHint")}>
              <BadgeCheck className="h-4 w-4" /> {t("confirmReview")}
            </Button>
          )}
          {isSuper && !r.is_system && (
            <Button variant="ghost" size="icon" className="ms-auto hover:bg-red-500/10 hover:text-red-400" aria-label={t("delete")} onClick={onDelete}>
              <Trash2 className="h-4 w-4" />
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

/** Modules covered by a role, as compact chips. */
function PermissionSummary({ codes }: { codes: string[] }) {
  const tp = useTranslations("Perm");
  const modules = MODULE_ORDER.filter((m) => codes.some((c) => moduleOf(c) === m));
  if (!modules.length) return <p className="text-xs text-slate-500">{tp("selfServiceOnly")}</p>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {modules.map((m) => (
        <span key={m} className="rounded-md bg-violet-500/10 px-2 py-0.5 text-[11px] text-violet-200">{tp(`module_${m}`)}</span>
      ))}
    </div>
  );
}

function RoleDialog({ value, catalog, readOnly, onClose }: { value: Partial<AccessRole>; catalog: PermissionCatalog; readOnly: boolean; onClose: () => void }) {
  const t = useTranslations("App");
  const roleName = useRoleName();
  const qc = useQueryClient();
  const [form, setForm] = useState<Partial<AccessRole>>(value);
  const [error, setError] = useState<string | null>(null);
  const level = (form.base_role ?? "HR_MANAGER") as UserRole;
  const allowed = new Set(catalog.allowed[level] ?? []);
  const selected = new Set((form.permissions ?? []).filter((c) => allowed.has(c)));

  const save = useMutation({
    mutationFn: () => usersService.saveRole({ id: form.id, name: form.name, description: form.description, base_role: form.base_role, permissions: [...selected] }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["access-roles"] });
      qc.invalidateQueries({ queryKey: ["auth", "profile"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-6xl" title={form.id ? (form.is_system ? roleName(form as AccessRole) : t("editRole")) : t("addRole")} description={t("roleDialogHint")}>
        <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          {!form.is_system && (
            <div className="grid gap-4 md:grid-cols-3">
              <Field label={t("name")}><Input required disabled={readOnly} value={form.name ?? ""} placeholder={t("roleNamePlaceholder")} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <Field label={t("roleScope")} hint={t("roleScopeHint")}>
                <Select disabled={readOnly || !!form.id} value={level} onChange={(e) => setForm({ ...form, base_role: e.target.value as AccessRole["base_role"] })}>
                  {(["HR_MANAGER", "DEPT_MANAGER", "EMPLOYEE"] as const).map((l) => <option key={l} value={l}>{t(`scope_${l}`)}</option>)}
                </Select>
              </Field>
              <Field label={t("description")}>
                <Input disabled={readOnly} value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </Field>
            </div>
          )}
          <PermissionMatrix
            catalog={catalog}
            allowed={allowed}
            selected={selected}
            readOnly={readOnly}
            onChange={(codes) => setForm({ ...form, permissions: codes })}
          />
          {!readOnly && <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>}
        </form>
      </DialogContent>
    </Dialog>
  );
}

type Row = { feature: string; codes: string[] };
type Group = { module: string; rows: Row[]; codes: string[] };

const MODULE_ICON: Record<string, LucideIcon> = {
  users: UserCog, employees: Users, structure: Network, attendance: Clock, leaves: CalendarDays, requests: ClipboardList,
  payroll: Wallet, performance: Target, assets: Package, organization: Building2, biometrics: Fingerprint,
  reports: BarChart3, team: UsersRound,
};

/** A small on/off switch (the permission is the checkbox underneath, for keyboards and screen readers). */
function Switch({ on, disabled, onChange, label }: { on: boolean; disabled?: boolean; onChange: (on: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} disabled={disabled} onClick={() => onChange(!on)}
      className={cn(
        "relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500/60",
        on ? "bg-violet-600" : "bg-white/10", disabled ? "cursor-default opacity-70" : "cursor-pointer",
      )}>
      {/* the knob stays white in both themes */}
      <span className={cn("absolute h-4 w-4 rounded-full shadow transition-all", on ? "start-[18px]" : "start-0.5")} style={{ background: "#fff" }} />
    </button>
  );
}

/**
 * Every permission laid out like the dashboard: the sections of the sidebar on the side,
 * and for the chosen section a card per page or tab with a switch per action
 * (view, add, edit, approve…). Any action includes viewing its screen; switching
 * "view" off switches the screen's other actions off. Each action shows its
 * sensitivity; conflicting duties are flagged.
 */
export function PermissionMatrix({
  catalog,
  allowed,
  selected,
  readOnly,
  onChange,
}: {
  catalog: PermissionCatalog;
  allowed: Set<string>;
  selected: Set<string>;
  readOnly?: boolean;
  onChange?: (codes: string[]) => void;
}) {
  const t = useTranslations("App");
  const tp = useTranslations("Perm");
  const [query, setQuery] = useState("");
  const risk = useMemo(() => new Map(catalog.permissions.map((p) => [p.code, p.risk])), [catalog]);

  const groups: Group[] = useMemo(() => {
    const byModule = new Map<string, Map<string, string[]>>();
    for (const p of catalog.permissions) {
      if (!allowed.has(p.code)) continue;
      const features = byModule.get(p.module) ?? new Map<string, string[]>();
      features.set(p.feature, [...(features.get(p.feature) ?? []), p.code]);
      byModule.set(p.module, features);
    }
    return MODULE_ORDER.filter((m) => byModule.has(m)).map((m) => {
      const rows = [...byModule.get(m)!].map(([feature, codes]) => ({ feature, codes }));
      return { module: m, rows, codes: rows.flatMap((r) => r.codes) };
    });
  }, [catalog, allowed]);
  const [active, setActive] = useState<string>(() => (groups.find((g) => g.codes.some((c) => selected.has(c))) ?? groups[0])?.module ?? "");

  // the search looks through every section: section, page / tab, or action names
  const q = query.trim().toLowerCase();
  const found = useMemo(() => {
    if (!q) return null;
    const hit = (s: string) => s.toLowerCase().includes(q);
    return groups
      .map((g) => hit(tp(`module_${g.module}`)) ? g : {
        ...g,
        rows: g.rows.filter((r) => hit(tp(`f_${keyOf(r.feature)}`)) || r.codes.some((c) => hit(tp(`a_${keyOf(c)}`)))),
      })
      .filter((g) => g.rows.length);
  }, [groups, q, tp]);

  const all = groups.flatMap((g) => g.codes);
  const sensitive = [...selected].filter((c) => SENSITIVE.includes(risk.get(c) ?? "low")).length;
  const conflicts: PermissionConflict[] = catalog.conflicts.filter((c) => selected.has(c.a) && selected.has(c.b));

  const emit = (next: Set<string>) => onChange?.([...next].filter((c) => allowed.has(c)));
  const toggle = (code: string, on: boolean) => {
    const next = new Set(selected);
    const view = `${featureOf(code)}.view`;
    if (on) {
      next.add(code);
      if (code !== view && allowed.has(view)) next.add(view); // acting on a screen needs seeing it
    } else {
      next.delete(code);
      if (code === view) for (const c of [...next]) if (featureOf(c) === featureOf(code)) next.delete(c);
    }
    emit(next);
  };
  const setMany = (codes: string[], on: boolean) => {
    const next = new Set(selected);
    for (const c of codes) {
      if (on) next.add(c);
      else next.delete(c);
    }
    emit(next);
  };
  /** only the "view" of each screen */
  const viewOnly = (codes: string[]) => {
    const next = new Set([...selected].filter((c) => !codes.includes(c)));
    for (const c of codes) if (actionOf(c) === "view") next.add(c);
    emit(next);
  };

  if (!groups.length) return <p className="rounded-xl border border-white/[0.06] p-4 text-sm text-slate-400">{t("employeeLevelNoPermissions")}</p>;
  const current = groups.find((g) => g.module === active) ?? groups[0];
  const shown = found ?? [current];

  return (
    <div className="overflow-hidden rounded-2xl border border-white/[0.06] bg-slate-950/30">
      {/* summary bar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-white/[0.06] p-3">
        <div className="relative min-w-52 flex-1">
          <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <Input className="ps-9" placeholder={t("permSearch")} value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <span className="rounded-full bg-violet-500/15 px-2.5 py-1 text-xs font-medium text-violet-200">{t("permSelected", { count: selected.size, total: all.length })}</span>
        {sensitive > 0 && <span className="inline-flex items-center gap-1 rounded-full bg-red-500/10 px-2.5 py-1 text-xs text-red-400"><ShieldAlert className="h-3.5 w-3.5" /> {t("sensitiveCount", { count: sensitive })}</span>}
        {!readOnly && (
          <div className="flex flex-wrap gap-1">
            <Button type="button" size="sm" variant="ghost" onClick={() => viewOnly(all)}><Eye className="h-3.5 w-3.5" /> {t("permViewOnlyAll")}</Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setMany(all, false)}>{t("clearAll")}</Button>
          </div>
        )}
      </div>
      {conflicts.length > 0 && (
        <div className="space-y-0.5 border-b border-amber-500/20 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
          <p className="flex items-center gap-1.5 font-semibold"><AlertTriangle className="h-4 w-4" /> {t("conflictTitle")}</p>
          {conflicts.map((c) => <p key={c.key}>{tp(`conflict_${c.key}`)}</p>)}
        </div>
      )}

      <div className="grid md:h-[58vh] md:grid-cols-[17rem_1fr]">
        {/* sections of the dashboard */}
        <nav className={cn("flex gap-1 overflow-x-auto border-b border-white/[0.06] p-2 md:flex-col md:overflow-y-auto md:border-b-0 md:border-e", found && "opacity-50")}>
          {groups.map((g) => {
            const Icon = MODULE_ICON[g.module] ?? KeyRound;
            const n = g.codes.filter((c) => selected.has(c)).length;
            const isActive = !found && g.module === current.module;
            return (
              <button key={g.module} type="button" onClick={() => { setQuery(""); setActive(g.module); }}
                className={cn(
                  "group flex shrink-0 items-center gap-2.5 rounded-xl px-3 py-2 text-start text-sm transition-colors",
                  isActive ? "bg-violet-600 text-white on-accent" : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200",
                )}>
                <Icon className={cn("h-4 w-4 shrink-0", isActive ? "text-white" : n ? "text-violet-400" : "text-slate-500")} />
                <span className="min-w-0 flex-1 truncate">{tp(`module_${g.module}`)}</span>
                <span className={cn("rounded-full px-1.5 py-0.5 text-[10px] tabular-nums",
                  isActive ? "bg-white/20 text-white" : n === g.codes.length ? "bg-violet-600 text-white" : n ? "bg-violet-500/20 text-violet-400" : "bg-white/[0.05] text-slate-500")}>
                  {n}/{g.codes.length}
                </span>
              </button>
            );
          })}
        </nav>

        {/* pages / tabs of the chosen section, an action switch each */}
        <div className="min-w-0 space-y-5 overflow-y-auto p-4">
          {shown.map((g) => {
            const n = g.codes.filter((c) => selected.has(c)).length;
            return (
              <section key={g.module} className="space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-base font-semibold text-white">{tp(`module_${g.module}`)}</h3>
                  <span className="text-xs text-slate-500">{t("permSelected", { count: n, total: g.codes.length })}</span>
                  {!readOnly && (
                    <div className="ms-auto flex gap-1">
                      <Button type="button" size="sm" variant="ghost" onClick={() => viewOnly(g.codes)}><Eye className="h-3.5 w-3.5" /> {t("permViewOnly")}</Button>
                      <Button type="button" size="sm" variant="ghost" onClick={() => setMany(g.codes, n !== g.codes.length)}>
                        {n === g.codes.length ? t("clearAll") : t("selectAll")}
                      </Button>
                    </div>
                  )}
                </div>
                <div className="grid gap-3 xl:grid-cols-2">
                  {g.rows.map((r) => {
                    const on = r.codes.filter((c) => selected.has(c)).length;
                    return (
                      <div key={r.feature} className={cn("rounded-xl border p-3.5 transition-colors", on ? "border-violet-500/30 bg-violet-500/[0.05]" : "border-white/[0.06] bg-white/[0.02]")}>
                        <div className="mb-2.5">
                          <p className="text-sm font-medium text-white">{tp(`f_${keyOf(r.feature)}`)}</p>
                          <p className="mt-0.5 text-[11px] text-slate-500">{tp(`f_${keyOf(r.feature)}_where`)}</p>
                        </div>
                        <div className="space-y-1">
                          {r.codes.map((code) => {
                            const level = risk.get(code) ?? "low";
                            return (
                              <div key={code} className="flex items-center gap-3 rounded-lg px-1 py-1.5">
                                <div className="min-w-0 flex-1">
                                  <p className="flex items-center gap-1.5 text-sm text-slate-200">
                                    {tp(`a_${keyOf(code)}`)}
                                    {SENSITIVE.includes(level) && (
                                      <span className={cn("rounded px-1.5 py-px text-[10px]", level === "critical" ? "bg-red-500/15 text-red-300" : "bg-amber-500/15 text-amber-300")}>
                                        {tp(`risk_${level}`)}
                                      </span>
                                    )}
                                  </p>
                                  <p className="text-[11px] leading-relaxed text-slate-500">{tp(`h_${keyOf(code)}`)}</p>
                                </div>
                                <Switch on={selected.has(code)} disabled={readOnly} label={tp(`a_${keyOf(code)}`)} onChange={(v) => toggle(code, v)} />
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            );
          })}
          {found && !found.length && <p className="py-10 text-center text-sm text-slate-500">{t("noResults")}</p>}
        </div>
      </div>
    </div>
  );
}

/**
 * Read-only summary of what a set of permissions allows, compact enough for a form:
 * a card per section of the dashboard, each page / tab with the actions granted.
 */
export function PermissionList({ catalog, selected, all }: { catalog: PermissionCatalog; selected: Set<string>; all?: boolean }) {
  const t = useTranslations("App");
  const tp = useTranslations("Perm");
  const granted = catalog.permissions.filter((p) => all || selected.has(p.code));
  if (!granted.length) return <p className="rounded-xl border border-white/[0.06] p-3 text-sm text-slate-400">{tp("selfServiceOnly")}</p>;
  if (all) return <p className="rounded-xl border border-violet-500/20 bg-violet-500/[0.06] p-3 text-sm text-violet-200">{t("allPermissions")}</p>;
  const sensitive = granted.filter((p) => SENSITIVE.includes(p.risk)).length;
  const modules = MODULE_ORDER.filter((m) => granted.some((p) => p.module === m));
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
        <span className="rounded-full bg-violet-500/15 px-2 py-0.5 text-violet-300">{t("permissionCount", { count: granted.length })}</span>
        {sensitive > 0 && <span className="inline-flex items-center gap-1 text-red-400"><ShieldAlert className="h-3.5 w-3.5" /> {t("sensitiveCount", { count: sensitive })}</span>}
      </p>
      <div className="grid max-h-72 grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-2 overflow-y-auto pe-1">
        {modules.map((m) => {
          const Icon = MODULE_ICON[m] ?? KeyRound;
          const features = [...new Set(granted.filter((p) => p.module === m).map((p) => p.feature))];
          return (
            <div key={m} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
              <p className="mb-2 flex items-center gap-2 text-sm font-medium text-white"><Icon className="h-4 w-4 text-violet-400" /> {tp(`module_${m}`)}</p>
              <div className="space-y-1.5">
                {features.map((f) => (
                  <div key={f}>
                    <p className="text-xs text-slate-300">{tp(`f_${keyOf(f)}`)}</p>
                    <div className="mt-0.5 flex flex-wrap gap-1">
                      {granted.filter((p) => p.feature === f).map((p) => (
                        <span key={p.code} className={cn("rounded px-1.5 py-px text-[10px]",
                          p.risk === "critical" ? "bg-red-500/15 text-red-400" : p.risk === "high" ? "bg-amber-500/15 text-amber-400" : "bg-white/[0.06] text-slate-400")}>
                          {tp(`a_${keyOf(p.code)}`)}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
