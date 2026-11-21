"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { KeyRound, MonitorCheck, Pencil, Search, UserCheck, UserX, Users, Wand2 } from "lucide-react";
import { SectionHeader } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select } from "@/components/ui/form";
import { usersService, type UserPayload } from "@/services/users";
import { employeeService } from "@/services/employees";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/utils";
import { UserAvatar } from "@/components/common/user-avatar";
import type { AccessRole, User, UserRole } from "@/types";
import { LEVEL_VARIANT, PermissionList } from "./roles-tab";
import { SignInToggles, type SignInPatch } from "./sign-in-toggles";

// The back-office levels (only a Super Admin grants them)
const STAFF: UserRole[] = ["SUPER_ADMIN", "HR_MANAGER"];
const LEVELS: UserRole[] = ["EMPLOYEE", "DEPT_MANAGER", "HR_MANAGER", "SUPER_ADMIN"];
const PAGE_SIZE = 25;

/**
 * Who someone is, in one list: the built-in roles (one per reach) and the custom roles,
 * (what each reaches shows with its permissions). Picking a role sets the account's level (its reach) too.
 */
export function RolePicker({ level, accessRole, roles, levels, disabled, onChange }: {
  level: UserRole;
  accessRole?: string | null;
  roles: AccessRole[];
  levels: { value: UserRole; disabled?: boolean }[];
  disabled?: boolean;
  onChange: (level: UserRole, accessRole: string | null) => void;
}) {
  const t = useTranslations("App");
  return (
    <Field label={t("accountRole")}>
      <Select disabled={disabled} value={accessRole ? `role:${accessRole}` : `level:${level}`} onChange={(e) => {
        const [kind, id] = e.target.value.split(":");
        if (kind === "level") return onChange(id as UserRole, null);
        const picked = roles.find((r) => r.id === id);
        if (picked) onChange(picked.base_role, picked.id);
      }}>
        <optgroup label={t("builtInRoles")}>
          {levels.map((l) => <option key={l.value} value={`level:${l.value}`} disabled={l.disabled}>{t(`level_${l.value}`)}</option>)}
        </optgroup>
        {roles.length > 0 && (
          <optgroup label={t("customRoles")}>
            {roles.map((r) => <option key={r.id} value={`role:${r.id}`}>{r.name}</option>)}
          </optgroup>
        )}
      </Select>
    </Field>
  );
}

/** A random temporary password that passes the strength rules. */
export function generatePassword() {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
  const pick = (n: number) => Array.from(crypto.getRandomValues(new Uint32Array(n)), (x) => chars[x % chars.length]).join("");
  return `${pick(5)}-${pick(5)}-${pick(2)}!`;
}

/** Web dashboard accounts: the HR back office (HR department, back-office levels, Super Admins). */
export function UsersTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { user: me } = useAuth();
  const isSuper = me?.role === "SUPER_ADMIN";
  const [filters, setFilters] = useState({ search: "", role: "", is_active: "true" });
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<User | null>(null);
  const [granting, setGranting] = useState(false);
  const [resetting, setResetting] = useState<User | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["users", filters, page],
    queryFn: () =>
      usersService.list({
        page, page_size: PAGE_SIZE, ordering: "first_name", audience: "web",
        search: filters.search || undefined, role: filters.role || undefined, is_active: filters.is_active || undefined,
      }),
  });
  const toggleActive = useMutation({
    mutationFn: (u: User) => usersService.save({ id: u.id, is_active: !u.is_active }),
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ["users"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const canEdit = (u: User) => isSuper || !STAFF.includes(u.role) || u.id === me?.id;
  const setSignIn = useMutation({
    mutationFn: ({ u, patch }: { u: User; patch: SignInPatch }) => usersService.save({ id: u.id, ...patch }),
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ["users"] }); qc.invalidateQueries({ queryKey: ["employees"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const set = (patch: Partial<typeof filters>) => { setFilters({ ...filters, ...patch }); setPage(1); };

  const columns: Column<User>[] = [
    {
      key: "user",
      header: t("user"),
      render: (u) => (
        <div className="flex min-w-0 items-center gap-3">
          <UserAvatar src={u.avatar} name={u.full_name || u.email} className="h-8 w-8 text-[11px] shadow-none" />
          <div className="min-w-0">
          <p className="font-medium text-white">{u.full_name || `${u.first_name} ${u.last_name}`}{u.id === me?.id && <span className="ms-2 text-xs text-violet-400">({t("you")})</span>}</p>
          <p className="text-xs text-slate-500" dir="ltr">{u.email}</p>
          </div>
        </div>
      ),
    },
    {
      key: "role",
      header: t("accountRole"),
      render: (u) => (
        <div className="space-y-0.5">
          <Badge variant={LEVEL_VARIANT[u.role]} className="whitespace-nowrap">{u.access_role_name || t(`level_${u.role}`)}</Badge>
          <p className="whitespace-nowrap text-[11px] text-slate-500">{t(`scope_${u.role}`)}</p>
        </div>
      ),
    },
    {
      key: "signIn",
      header: t("signIn"),
      render: (u) => (
        <SignInToggles
          name={u.full_name}
          web={u.role === "SUPER_ADMIN" || Boolean(u.web_enabled)}
          app={Boolean(u.app_enabled)}
          lockWeb={u.role === "SUPER_ADMIN" || u.id === me?.id}
          disabled={setSignIn.isPending}
          onChange={canEdit(u) ? (patch) => setSignIn.mutate({ u, patch }) : undefined}
        />
      ),
    },
    { key: "employee", header: t("employeeProfile"), render: (u) => u.employee_code ? <span className="whitespace-nowrap text-slate-300">{u.employee_code}</span> : <span className="whitespace-nowrap text-xs text-slate-500">{t("withoutEmployeeProfile")}</span> },
    { key: "login", header: t("lastLogin"), render: (u) => <span className="whitespace-nowrap text-xs text-slate-400">{u.last_login ? formatDate(u.last_login) : t("never")}</span> },
    { key: "status", header: t("status"), render: (u) => <Badge variant={u.is_active ? "success" : "neutral"} className="whitespace-nowrap">{u.is_active ? t("active") : t("disabled")}</Badge> },
    {
      key: "actions",
      header: "",
      render: (u) => canEdit(u) && (
        <div className="flex gap-1">
          <Button variant="ghost" size="icon" aria-label={t("edit")} onClick={() => setEditing(u)}><Pencil className="h-4 w-4" /></Button>
          <Button variant="ghost" size="icon" aria-label={t("resetPassword")} onClick={() => setResetting(u)}><KeyRound className="h-4 w-4" /></Button>
          {u.id !== me?.id && (
            <Button variant="ghost" size="icon" aria-label={u.is_active ? t("disable") : t("enable")}
              className={u.is_active ? "hover:text-red-400" : "hover:text-emerald-400"}
              onClick={() => (!u.is_active || window.confirm(t("confirmDisableUser", { name: u.full_name }))) && toggleActive.mutate(u)}>
              {u.is_active ? <UserX className="h-4 w-4" /> : <UserCheck className="h-4 w-4" />}
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={Users}
        title={t("webUsers")}
        description={t("webUsersHelp")}
        actions={<Button onClick={() => setGranting(true)}><MonitorCheck className="h-4 w-4" /> {t("grantWebAccess")}</Button>}
      />
      <div className="flex flex-wrap gap-3">
        <div className="relative min-w-60 flex-1">
          <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <Input className="ps-9" placeholder={t("searchUsers")} value={filters.search} onChange={(e) => set({ search: e.target.value })} />
        </div>
        <Select className="w-48" value={filters.role} onChange={(e) => set({ role: e.target.value })}>
          <option value="">{t("allLevels")}</option>
          {STAFF.map((l) => <option key={l} value={l}>{t(`level_${l}`)}</option>)}
        </Select>
        <Select className="w-40" value={filters.is_active} onChange={(e) => set({ is_active: e.target.value })}>
          <option value="true">{t("active")}</option>
          <option value="false">{t("disabled")}</option>
          <option value="">{t("all")}</option>
        </Select>
      </div>
      <FormError message={error} />
      <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} isLoading={isLoading} emptyMessage={t("noUsers")} />
      {editing && <UserDialog user={editing} onClose={() => setEditing(null)} />}
      {granting && <GrantAccessDialog onClose={() => setGranting(false)} />}
      {resetting && <ResetPasswordDialog user={resetting} onClose={() => setResetting(null)} />}
    </div>
  );
}

/** What a level + permission role lets the account do (read only). */
export function EffectivePermissions({ level, accessRole, title = true }: { level: UserRole; accessRole?: string | null; title?: boolean }) {
  const t = useTranslations("App");
  const { data: roles } = useQuery({ queryKey: ["access-roles"], queryFn: usersService.roles });
  const { data: catalog } = useQuery({ queryKey: ["permission-catalog"], queryFn: usersService.catalog });
  if (!catalog) return null;
  const role = effectiveRoleOf(roles?.results ?? [], level, accessRole);
  const allowed = new Set(catalog.allowed[level] ?? []);
  const selected = new Set((role?.permissions ?? []).filter((c) => allowed.has(c)));
  return (
    <div className="space-y-2">
      {title && <p className="text-sm font-medium text-slate-300">{t("effectivePermissions")}</p>}
      <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5 text-xs">
        <span className="font-medium text-slate-200">{t("roleReach")}: {t(`scope_${level}`)}</span>
        <span className="block text-slate-500">{t(`levelHelp_${level}`)}</span>
      </div>
      <PermissionList catalog={catalog} selected={selected} all={level === "SUPER_ADMIN"} />
      {level !== "SUPER_ADMIN" && <p className="text-xs text-slate-500">{t("effectivePermissionsHint")}</p>}
    </div>
  );
}

const effectiveRoleOf = (roles: AccessRole[], level: UserRole, accessRole?: string | null) =>
  roles.find((r) => (accessRole ? r.id === accessRole : r.is_system && r.base_role === level));

/**
 * Give an existing employee dashboard (web) sign-in: pick the person, then their
 * level, role and permissions. Someone new is registered as an employee first.
 */
function GrantAccessDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("App");
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });
  const { data: user } = useQuery({ queryKey: ["user", picked], queryFn: () => usersService.get(picked!), enabled: Boolean(picked) });
  if (picked && user) return <UserDialog user={user} grant onClose={onClose} />;

  const q = search.trim().toLowerCase();
  const rows = (data?.results ?? [])
    .filter((e) => !e.web_enabled && e.role !== "SUPER_ADMIN")
    .filter((e) => !q || `${e.full_name} ${e.employee_code} ${e.department_name ?? ""}`.toLowerCase().includes(q));

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("grantWebAccess")} description={t("grantWebAccessHint")}>
        <div className="space-y-3">
          <div className="relative">
            <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input className="ps-9" placeholder={t("searchEmployees")} value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <div className="max-h-72 space-y-0.5 overflow-y-auto rounded-lg border border-white/[0.06] bg-slate-950/40 p-1.5">
            {isLoading ? (
              <p className="py-4 text-center text-sm text-slate-500">…</p>
            ) : rows.length ? (
              rows.map((e) => (
                <button key={e.id} type="button" onClick={() => setPicked(e.user)}
                  className="flex w-full items-center gap-3 rounded-md px-2 py-2 text-start hover:bg-white/[0.06]">
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-200">{e.full_name}</span>
                  <span className="shrink-0 text-xs text-slate-500">{e.employee_code}{e.department_name ? ` · ${e.department_name}` : ""}</span>
                </button>
              ))
            ) : (
              <p className="py-4 text-center text-sm text-slate-500">{q ? t("noMatches") : t("everyoneHasWeb")}</p>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** An account's access level, permission role and effective permissions; opened from Users or from Employees. */
export function AccessDialog({ userId, onClose }: { userId: string; onClose: () => void }) {
  const { data: user } = useQuery({ queryKey: ["user", userId], queryFn: () => usersService.get(userId) });
  return user ? <UserDialog user={user} onClose={onClose} /> : null;
}

function UserDialog({ user, grant, onClose }: { user: User; grant?: boolean; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { user: me } = useAuth();
  const isSuper = me?.role === "SUPER_ADMIN";
  const self = user.id === me?.id;
  const [form, setForm] = useState<UserPayload & { id: string }>({
    id: user.id, first_name: user.first_name, last_name: user.last_name, role: user.role, access_role: user.access_role ?? null,
    must_change_password: user.must_change_password, preferred_language: user.preferred_language,
    // granting web sign-in: open the web side, on a back-office level unless they already have one
    ...(grant ? { web_enabled: true, role: STAFF.includes(user.role) || !isSuper ? user.role : "HR_MANAGER", access_role: null } : {}),
  });
  const [error, setError] = useState<string | null>(null);
  const { data: roles } = useQuery({ queryKey: ["access-roles"], queryFn: usersService.roles });

  const level = form.role ?? user.role;
  // a non-Super-Admin can't hand out the back-office roles, but still sees the one the account has
  const customRoles = (roles?.results ?? []).filter((r) => !r.is_system && (isSuper || !STAFF.includes(r.base_role) || r.id === user.access_role));

  const save = useMutation({
    mutationFn: () => usersService.save(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["users"] });
      qc.invalidateQueries({ queryKey: ["user", user.id] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["access-roles"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-3xl" title={`${t(grant ? "grantWebAccess" : "accessAndPermissions")} · ${user.full_name}`} description={user.employee_code ? `${t("code")}: ${user.employee_code}` : t("withoutEmployeeProfile")}>
        <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("firstName")}><Input required value={form.first_name ?? ""} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></Field>
            <Field label={t("lastName")}><Input required value={form.last_name ?? ""} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></Field>
            <div className="sm:col-span-2">
              <RolePicker disabled={self} level={level} accessRole={form.access_role} roles={customRoles}
                levels={LEVELS.map((l) => ({ value: l, disabled: l !== user.role && STAFF.includes(l) && !isSuper }))}
                onChange={(role, accessRole) => setForm({ ...form, role, access_role: accessRole })} />
            </div>
          </div>
          {!STAFF.includes(level) || isSuper ? null : <p className="text-xs text-amber-400">{t("staffOnlySuperAdmin")}</p>}

          <EffectivePermissions level={level} accessRole={form.access_role} />

          <div className="flex flex-wrap gap-6">
            <Checkbox label={t("mustChangePasswordLabel")} checked={form.must_change_password ?? false} onChange={(e) => setForm({ ...form, must_change_password: e.target.checked })} />
          </div>
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function ResetPasswordDialog({ user, onClose }: { user: Pick<User, "id" | "full_name">; onClose: () => void }) {
  const t = useTranslations("App");
  const [password, setPassword] = useState(generatePassword);
  const [mustChange, setMustChange] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const reset = useMutation({
    mutationFn: () => usersService.resetPassword(user.id, password, mustChange),
    onSuccess: () => setDone(true),
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("resetPassword")} description={t("resetPasswordHint", { name: user.full_name })}>
        <div className="space-y-4">
          <FormError message={error} />
          {done ? (
            <p className="rounded-lg bg-emerald-500/10 p-3 text-sm text-emerald-300">{t("passwordResetDone")}</p>
          ) : (
            <>
              <Field label={t("newPasswordLabel")} hint={t("passwordShareHint")}>
                <div className="flex gap-2">
                  <Input allow="noArabic" dir="ltr" minLength={10} required value={password} onChange={(e) => setPassword(e.target.value)} />
                  <Button type="button" variant="outline" size="icon" aria-label={t("generate")} onClick={() => setPassword(generatePassword())}><Wand2 className="h-4 w-4" /></Button>
                </div>
              </Field>
              <Checkbox label={t("mustChangeAtNextLogin")} checked={mustChange} onChange={(e) => setMustChange(e.target.checked)} />
              <Button className="w-full" onClick={() => reset.mutate()} disabled={reset.isPending || password.length < 10}>{t("resetPassword")}</Button>
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
