"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { AlertTriangle, Archive, ArchiveRestore, Briefcase, Clock, Gavel, History, KeyRound, Network, Pencil, ShieldCheck, Smartphone, UserCheck, UserPlus, UserRound, UserX, Users, Wallet, Wand2, type LucideIcon } from "lucide-react";
import { ancestors, payBand, TitleOptions, TitleSummary, treeOrder } from "@/components/organization/structure-tab";
import { RoleGuard } from "@/components/auth/role-guard";
import { PageHeader, StatusBadge } from "@/components/common/page";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator } from "@/components/ui/dropdown-menu";
import { Badge } from "@/components/ui/badge";
import { AccessDialog, EffectivePermissions, generatePassword, ResetPasswordDialog, RolePicker } from "@/components/users/users-tab";
import { SignInToggles, type SignInPatch } from "@/components/users/sign-in-toggles";
import { DeviceCodeDialog, DeviceCodeView } from "@/components/users/activation";
import { SignupRequestsCard, type SignupRequest } from "@/components/employees/signup-requests";
import { usersService } from "@/services/users";
import { ActionDialog, EmployeeActionsDialog, InvestigationBadge, NewActionMenu } from "@/components/employees/actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select } from "@/components/ui/form";
import { employeeService, type UniqueField, type UniqueHolder } from "@/services/employees";
import { orgService } from "@/services/org";
import { payrollService } from "@/services/payroll";
import { DIRECTORY } from "@/lib/access";
import { useAuth } from "@/hooks/use-auth";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, formatDate } from "@/lib/utils";
import type { ActionType, Employee, UserRole } from "@/types";

const PAGE_SIZE = 25;
const EMPLOYMENT_STATUSES = ["ACTIVE", "PROBATION", "ON_LEAVE", "SUSPENDED", "TERMINATED", "RESIGNED"];
// filter value for soft-deleted employees (not an employment status)
const ARCHIVED = "__archived";
const EMPLOYMENT_TYPES = ["FULL_TIME", "PART_TIME", "CONTRACT", "INTERN", "FREELANCE"];

export default function EmployeesPage() {
  const t = useTranslations("App");
  const tStatus = useTranslations("Status");
  const qc = useQueryClient();
  const { can, user: me } = useAuth();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [department, setDepartment] = useState("");
  const [status, setStatus] = useState("");
  // ?new=1 (e.g. from the Users page): open the "add employee" form straight away
  const params = useSearchParams();
  const [editing, setEditing] = useState<Employee | "new" | null>(params.get("new") ? "new" : null);
  // adding the employee from an account request
  const [fromRequest, setFromRequest] = useState<SignupRequest | null>(null);
  const [access, setAccess] = useState<string | null>(null);
  const [history, setHistory] = useState<Employee | null>(null);
  const [newAction, setNewAction] = useState<{ employee: Employee; type: ActionType } | null>(null);
  const tActions = useTranslations("Actions");
  const tStructure = useTranslations("Structure");
  const [resetting, setResetting] = useState<Employee | null>(null);
  const [activating, setActivating] = useState<Employee | null>(null);
  // app sign-in: users.manage; back-office accounts only by a Super Admin (as the API)
  const canLogin = (e: Employee) =>
    can("users.accounts.manage") && (me?.role === "SUPER_ADMIN" || !["SUPER_ADMIN", "HR_MANAGER"].includes(e.role));
  const archived = status === ARCHIVED;

  const { data, isLoading } = useQuery({
    queryKey: ["employees", page, search, department, status],
    queryFn: () =>
      employeeService.getEmployees({
        page,
        page_size: PAGE_SIZE,
        search: search || undefined,
        department: department || undefined,
        employment_status: status && !archived ? status : undefined,
        archived: archived || undefined,
      }),
  });
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });

  const archive = useMutation({
    mutationFn: (id: string) => employeeService.deleteEmployee(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });
  const toggleLogin = useMutation({
    mutationFn: (e: Employee) => usersService.save({ id: e.user, is_active: !e.login_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });
  const setSignIn = useMutation({
    mutationFn: ({ e, patch }: { e: Employee; patch: SignInPatch }) => usersService.save({ id: e.user, ...patch }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });
  const restore = useMutation({
    mutationFn: (id: string) => employeeService.restoreEmployee(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });

  const columns: Column<Employee>[] = [
    { key: "code", header: t("code"), render: (e) => <span className="font-mono text-xs font-semibold text-violet-400" dir="ltr">{e.employee_code}</span> },
    {
      key: "name",
      header: t("name"),
      render: (e) => (
        <div>
          <p className="flex items-center gap-2 font-medium text-white">
            {e.full_name} <InvestigationBadge count={e.open_investigations} />
            {e.login_active === false && !e.archived && (
              <Badge variant="neutral" className="gap-1 whitespace-nowrap text-[10px]"><UserX className="h-3 w-3" /> {t("loginDisabled")}</Badge>
            )}
          </p>
          <p className="text-xs text-slate-500">{e.email}</p>
        </div>
      ),
    },
    { key: "dept", header: t("department"), render: (e) => e.department_name },
    { key: "title", header: t("designation"), render: (e) => e.designation_title || <span className="text-xs text-amber-400">{tStructure("noJobAssigned")}</span> },
    {
      key: "status",
      header: t("status"),
      render: (e) => (
        <div className="space-y-0.5">
          <StatusBadge status={e.employment_status} />
          {e.date_of_leaving && <p className="text-[11px] text-slate-500">{tActions("lastDay")} {formatDate(e.date_of_leaving)}</p>}
        </div>
      ),
    },
    { key: "joined", header: t("joined"), render: (e) => formatDate(e.date_of_joining) },
    { key: "phone", header: t("phone"), render: (e) => e.phone_number || "—" },
    {
      key: "signIn",
      header: t("signIn"),
      render: (e) => !e.archived && (
        <div className="flex flex-col items-start gap-1">
          <SignInToggles
            name={e.full_name}
            web={Boolean(e.web_enabled)}
            app={Boolean(e.app_enabled)}
            lockWeb={e.role === "SUPER_ADMIN" || e.user === me?.id}
            disabled={setSignIn.isPending}
            onChange={canLogin(e) ? (patch) => setSignIn.mutate({ e, patch }) : undefined}
          />
          {e.phone_state === "WAITING" && (
            <button type="button" disabled={!canLogin(e)} onClick={() => setActivating(e)} title={t("deviceCodeTitle")}
              className="rounded-md bg-amber-500/10 px-1.5 py-0.5 text-[11px] text-amber-300 enabled:hover:bg-amber-500/20">
              {t("phoneNotBound")}
            </button>
          )}
        </div>
      ),
    },
    ...(can("employees.files.edit", "employees.files.archive", "employees.actions.view", "employees.actions.manage", "users.accounts.manage")
      ? [
          {
            key: "actions",
            header: "",
            render: (e: Employee) => (
              e.archived ? (
                can("employees.files.archive") && <Button size="sm" variant="outline" disabled={restore.isPending} onClick={() => restore.mutate(e.id)}>
                  <ArchiveRestore className="h-4 w-4" /> {tActions("restore")}
                </Button>
              ) : (
                <div className="flex gap-1">
                  {can("employees.files.edit") && (
                    <Button variant="ghost" size="icon" onClick={() => setEditing(e)} aria-label={t("edit")} title={t("edit")}>
                      <Pencil className="h-4 w-4" />
                    </Button>
                  )}
                  {can("employees.actions.view") && (
                    <Button variant="ghost" size="icon" onClick={() => setHistory(e)} aria-label={tActions("history")} title={tActions("history")}>
                      <History className="h-4 w-4" />
                    </Button>
                  )}
                  {(can("employees.actions.manage", "employees.files.archive") || canLogin(e)) && <NewActionMenu
                    showTypes={can("employees.actions.manage")}
                    onPick={(type) => setNewAction({ employee: e, type })}
                    extra={
                      <>
                        {canLogin(e) && (
                          <>
                            <DropdownMenuSeparator className="bg-white/[0.06]" />
                            <DropdownMenuLabel className="flex items-center justify-between gap-3 text-xs font-normal text-slate-500">
                              <span className="flex items-center gap-1.5"><Smartphone className="h-3.5 w-3.5" /> {t("appAccount")}</span>
                              <span>{t("lastLogin")}: {e.last_login ? formatDate(e.last_login) : t("never")}</span>
                            </DropdownMenuLabel>
                            {can("users.accounts.manage") && (
                              <DropdownMenuItem onClick={() => setAccess(e.user)}>
                                <ShieldCheck className="h-4 w-4" /> {t("accessAndPermissions")}
                              </DropdownMenuItem>
                            )}
                            {e.app_enabled && (
                              <DropdownMenuItem onClick={() => setActivating(e)}>
                                <Smartphone className="h-4 w-4" /> {t(e.phone_state === "BOUND" ? "changePhone" : "deviceCodeTitle")}
                              </DropdownMenuItem>
                            )}
                            <DropdownMenuItem onClick={() => setResetting(e)}>
                              <KeyRound className="h-4 w-4" /> {t("resetPassword")}
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              className={e.login_active ? "text-red-400" : "text-emerald-400"}
                              onClick={() => (!e.login_active || window.confirm(t("confirmDisableUser", { name: e.full_name }))) && toggleLogin.mutate(e)}
                            >
                              {e.login_active ? <UserX className="h-4 w-4" /> : <UserCheck className="h-4 w-4" />}
                              {e.login_active ? t("disableLogin") : t("enableLogin")}
                            </DropdownMenuItem>
                          </>
                        )}
                        {can("employees.files.archive") && (
                          <>
                            <DropdownMenuSeparator className="bg-white/[0.06]" />
                            <DropdownMenuItem
                              className="text-slate-400"
                              onClick={() => window.confirm(`${tActions("confirmArchive")}\n${e.full_name}`) && archive.mutate(e.id)}
                            >
                              <Archive className="h-4 w-4" /> {tActions("archive")}
                            </DropdownMenuItem>
                          </>
                        )}
                      </>
                    }
                  >
                    <Button variant="ghost" size="icon" aria-label={tActions("newAction")} title={tActions("newAction")}>
                      <Gavel className="h-4 w-4" />
                    </Button>
                  </NewActionMenu>}
                </div>
              )
            ),
          },
        ]
      : []),
  ];

  return (
    <RoleGuard permissions={[...DIRECTORY, "team.members.view"]}>
      <div className="space-y-8">
        <PageHeader
          title={t("employees")}
          subtitle={t("employeesSubtitle")}
          icon={Users}
          actions={
            can("employees.files.create") && (
              <Button onClick={() => setEditing("new")}>
                <UserPlus className="h-4 w-4" /> {t("addEmployee")}
              </Button>
            )
          }
        />
        {can("employees.files.create") && <SignupRequestsCard onAccept={(r) => { setFromRequest(r); setEditing("new"); }} />}
        <Card>
          <CardHeader>
            <div className="grid gap-3 sm:grid-cols-3">
              <Input placeholder={t("searchEmployee")} value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
              <Select value={department} onChange={(e) => { setDepartment(e.target.value); setPage(1); }}>
                <option value="">{t("allDepartments")}</option>
                {departments?.results.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>
              <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
                <option value="">{t("allStatuses")}</option>
                {EMPLOYMENT_STATUSES.map((s) => <option key={s} value={s}>{tStatus(s)}</option>)}
                {can("employees.files.archive") && <option value={ARCHIVED}>{tActions("archived")}</option>}
              </Select>
            </div>
          </CardHeader>
          <CardContent>
            <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} isLoading={isLoading} />
          </CardContent>
        </Card>
        {editing && <EmployeeDialog employee={editing === "new" ? null : editing} withWeb={editing === "new" && params.get("web") === "1"}
          fromRequest={editing === "new" ? fromRequest : null} onClose={() => { setEditing(null); setFromRequest(null); }} />}
        {access && <AccessDialog userId={access} onClose={() => setAccess(null)} />}
        {history && <EmployeeActionsDialog employee={history} onClose={() => setHistory(null)} />}
        {newAction && <ActionDialog employee={newAction.employee} type={newAction.type} onClose={() => setNewAction(null)} />}
        {resetting && <ResetPasswordDialog user={{ id: resetting.user, full_name: resetting.full_name }} onClose={() => setResetting(null)} />}
        {activating && <DeviceCodeDialog onClose={() => setActivating(null)} user={{
          id: activating.user, full_name: activating.full_name, login: activating.employee_code,
        }} />}
      </div>
    </RoleGuard>
  );
}

type FormState = Record<string, string | boolean | string[]>;

function EmployeeDialog({ employee, withWeb, fromRequest, onClose }: { employee: Employee | null; withWeb?: boolean; fromRequest?: SignupRequest | null; onClose: () => void }) {
  const [showPerms, setShowPerms] = useState(false);
  const t = useTranslations("App");
  const { can, user: me } = useAuth();
  const sensitive = can("employees.sensitive.view");
  const tStatus = useTranslations("Status");
  const tStructure = useTranslations("Structure");
  const qc = useQueryClient();
  const isNew = employee === null;
  const [error, setError] = useState<string | null>(null);

  const { data: detail } = useQuery({
    queryKey: ["employee", employee?.id],
    queryFn: () => employeeService.getEmployee(employee!.id),
    enabled: !isNew,
  });
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const { data: designations } = useQuery({ queryKey: ["designations"], queryFn: employeeService.getDesignations });
  const { data: shifts } = useQuery({ queryKey: ["shifts"], queryFn: orgService.shifts });
  const { data: policies } = useQuery({
    queryKey: ["payroll-policies"],
    queryFn: payrollService.policies,
    enabled: can("payroll.policies.manage"),
  });
  const { data: locations } = useQuery({ queryKey: ["locations"], queryFn: orgService.locations });
  const { data: accessRoles } = useQuery({
    queryKey: ["access-roles"], queryFn: usersService.roles, enabled: isNew && can("users.accounts.manage"), staleTime: 0,
  });
  const { data: managers } = useQuery({
    queryKey: ["employees", "all-for-select"],
    queryFn: () => employeeService.getEmployees({ page_size: 100 }),
  });

  const source = (detail ?? {}) as Record<string, unknown>;
  const [form, setForm] = useState<FormState>((): FormState =>
    employee === null
      ? fromRequest
        // from an account request: their details, and the password they chose (no password here)
        ? { password: "", must_change_password: false, user_role: "EMPLOYEE", signup_request: fromRequest.id,
            first_name: fromRequest.first_name, last_name: fromRequest.last_name, phone_number: fromRequest.phone_number,
            user_email: fromRequest.email, national_id: fromRequest.national_id, ...(fromRequest.channel === "web" ? { web_access: true } : {}) }
        : { password: generatePassword(), must_change_password: true, user_role: withWeb ? "HR_MANAGER" : "EMPLOYEE", ...(withWeb ? { web_access: true } : {}) }
      : {}
  );
  // only a Super Admin hands out the web back-office levels
  const levels: UserRole[] = me?.role === "SUPER_ADMIN" ? ["EMPLOYEE", "DEPT_MANAGER", "HR_MANAGER", "SUPER_ADMIN"] : ["EMPLOYEE", "DEPT_MANAGER"];
  const value = (k: string, fallback: string | boolean | string[] = "") =>
    (k in form ? form[k] : (source[k] as string | boolean | string[] | undefined) ?? fallback);
  const set = (k: string, v: string | boolean | string[]) => setForm((f) => ({ ...f, [k]: v }));
  // until HR ticks it themselves: web for the back-office levels
  const suggestedWeb = ["HR_MANAGER", "SUPER_ADMIN"].includes((form.user_role as string) ?? "EMPLOYEE");
  const chosenUnit = departments?.results.find((d) => d.id === value("department"));
  // the code: the chosen unit's code + the permanent number (a new hire's number is given on save)
  const { data: nextNumber } = useQuery({ queryKey: ["employee-next-number"], queryFn: employeeService.nextNumber, enabled: isNew });
  const number = isNew ? nextNumber : (source.employee_id as string | undefined);
  const codePreview = number ? (chosenUnit ? `${chosenUnit.code}-${number}` : number) : "";

  const mutation = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = { ...form };
      if (!payload.password) delete payload.password;
      for (const k of ["reports_to", "shift", "payroll_policy", "date_of_birth", "date_of_leaving", "biometric_id", "access_role"]) {
        if (payload[k] === "") payload[k] = null;
      }
      return isNew ? employeeService.createEmployee(payload) : employeeService.updateEmployee(employee!.id, payload as Partial<Employee>);
    },
    onSuccess: (saved) => {
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["signup-requests"] });
      // a new hire with the app: show the code that binds their phone
      const body = saved as unknown as { device_code?: string; employee_code?: string; data?: { device_code?: string; employee_code?: string } };
      const code = body.device_code ?? body.data?.device_code;
      if (isNew && code) setCreated({ code, login: body.employee_code ?? body.data?.employee_code });
      else onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const [created, setCreated] = useState<{ code: string; login?: string } | null>(null);
  const [activating, setActivating] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [multiDevice, setMultiDevice] = useState(Boolean(employee?.multi_device));

  // live duplicate check (code, e-mail, national ID, biometric ID) while typing
  const UNIQUE: Record<string, UniqueField> = {
    user_email: "email", phone_number: "phone", national_id: "national_id", biometric_id: "biometric_id",
  };
  const typed = Object.fromEntries(
    Object.entries(UNIQUE)
      .filter(([k]) => typeof form[k] === "string" && (form[k] as string).trim() && form[k] !== source[k])
      .map(([k, f]) => [f, (form[k] as string).trim()])
  ) as Partial<Record<UniqueField, string>>;
  const [checkFor, setCheckFor] = useState(typed);
  const typedKey = JSON.stringify(typed);
  useEffect(() => {
    const timer = setTimeout(() => setCheckFor(JSON.parse(typedKey)), 400);
    return () => clearTimeout(timer);
  }, [typedKey]);
  const { data: taken } = useQuery({
    queryKey: ["employee-unique", checkFor, employee?.id],
    queryFn: () => employeeService.checkUnique(checkFor, employee?.id),
    enabled: Object.keys(checkFor).length > 0,
  });
  const takenMessage = (k: string) => {
    const field = UNIQUE[k];
    const holder: UniqueHolder | null | undefined = field && checkFor[field] === typed[field] ? taken?.[field] : undefined;
    if (!holder) return undefined;
    const owner = holder.code ? `${holder.name} (${holder.code})` : holder.name;
    return `${t(`taken_${field}`, { owner })}${holder.archived ? ` ${t("takenArchived")}` : ""}`;
  };
  const duplicates = Object.keys(UNIQUE).some((k) => takenMessage(k));

  const text = (k: string, label: string, type = "text", required = false) => (
    <Field label={label} error={takenMessage(k)}>
      <Input type={type} required={required} value={value(k) as string} onChange={(e) => set(k, e.target.value)}
        aria-invalid={Boolean(takenMessage(k))} className={takenMessage(k) ? "border-red-500/60" : undefined} />
    </Field>
  );

  const date = (k: string, label: string, required = false) => (
    <Field label={label}><DateInput required={required} value={value(k) as string} onChange={(v) => set(k, v)} /></Field>
  );

  const selectedLocations = value("work_locations", []) as string[];

  const level = value("user_role", "EMPLOYEE") as UserRole;
  const customRoles = (accessRoles?.results ?? []).filter((r) => !r.is_system && (levels as string[]).includes(r.base_role));
  const roleName = customRoles.find((r) => r.id === value("access_role"))?.name ?? t(`level_${level}`);
  // where the person sits: the unit (as a tree) and whether they are its head
  const allUnits = departments?.results ?? [];
  const unitRows = treeOrder(allUnits.filter((d) => d.is_active || d.id === value("department")));
  const unitPath = chosenUnit ? [...ancestors(chosenUnit, new Map(allUnits.map((d) => [d.id, d]))).reverse(), chosenUnit] : [];
  const isHead = "make_head" in form ? Boolean(form.make_head) : !isNew && Boolean(chosenUnit?.head) && chosenUnit?.head === source.user;
  const otherHead = chosenUnit?.head && chosenUnit.head !== source.user ? chosenUnit.head_name : null;
  const headsElsewhere = ((source.headed_units ?? []) as NonNullable<Employee["headed_units"]>).filter((u) => u.id !== chosenUnit?.id);
  const showPay = sensitive || can("payroll.policies.manage");
  // the title's level may carry a pay band: say so when the salary falls outside it (it does not block saving)
  const job = designations?.results.find((d) => d.id === value("designation"));
  // once set, the title changes through a promotion / transfer / demotion (kept in the history)
  const titleLocked = !isNew && Boolean(source.designation);
  const band = payBand(job?.grade_salary_min, job?.grade_salary_max);
  const salaryText = String(value("base_salary") ?? "");
  const salary = Number(salaryText);
  const outsideBand = Boolean(band) && salaryText !== "" && (
    (job?.grade_salary_min != null && salary < Number(job.grade_salary_min)) || (job?.grade_salary_max != null && salary > Number(job.grade_salary_max)));

  if (created) {
    return (
      <Dialog open onOpenChange={(o) => !o && onClose()}>
        <DialogContent title={t("employeeAddedTitle")} description={t("employeeAddedPhone")}>
          <DeviceCodeView login={created.login} code={created.code} />
          <Button className="mt-4 w-full" onClick={onClose}>{t("done")}</Button>
        </DialogContent>
      </Dialog>
    );
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      {activating && employee && <DeviceCodeDialog onClose={() => setActivating(false)} user={{
        id: employee.user, full_name: employee.full_name, login: employee.employee_code,
      }} />}
      {resetting && employee && <ResetPasswordDialog user={{ id: employee.user, full_name: employee.full_name }} onClose={() => setResetting(false)} />}
      <DialogContent title={isNew ? t("addEmployee") : `${t("edit")} · ${employee?.full_name}`} description={isNew ? t("ef_hint") : undefined} className="max-w-4xl">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            mutation.mutate();
          }}
        >
          <FormError message={error} />

          <FormSection icon={UserRound} title={t("ef_personal")}>
            {isNew && text("first_name", t("firstName"), "text", true)}
            {isNew && text("last_name", t("lastName"), "text", true)}
            <Field label={t("phone")} hint={takenMessage("phone_number") ? undefined : t("phoneLoginHint")} error={takenMessage("phone_number")}>
              <Input type="tel" dir="ltr" value={value("phone_number") as string} onChange={(e) => set("phone_number", e.target.value)}
                aria-invalid={Boolean(takenMessage("phone_number"))} className={takenMessage("phone_number") ? "border-red-500/60" : undefined} />
            </Field>
            {date("date_of_birth", t("dateOfBirth"))}
            {sensitive && text("national_id", t("nationalId"))}
          </FormSection>

          {isNew && (
            <FormSection icon={KeyRound} title={t("ef_account")}
              action={can("users.accounts.manage") && (
                <Button type="button" size="sm" variant="outline" onClick={() => setShowPerms(true)}>
                  <ShieldCheck className="h-4 w-4" /> {t("ef_showPermissions")}
                </Button>
              )}>
              <Field label={t("emailOptional")} hint={takenMessage("user_email") ? undefined : t("emailOptionalHint")} error={takenMessage("user_email")}>
                <Input type="email" dir="ltr" value={value("user_email") as string} onChange={(e) => set("user_email", e.target.value)}
                  aria-invalid={Boolean(takenMessage("user_email"))} className={takenMessage("user_email") ? "border-red-500/60" : undefined} />
              </Field>
              {fromRequest ? (
                <div className="space-y-1 rounded-lg border border-violet-500/20 bg-violet-500/[0.05] p-3 text-sm sm:col-span-2">
                  <p className="font-medium text-violet-200">{t("fromSignupTitle")}</p>
                  <p className="text-xs text-slate-400">{t("fromSignupPassword")}{fromRequest.job_note ? ` · ${t("signupJobNote")}: ${fromRequest.job_note}` : ""}</p>
                </div>
              ) : (
                <>
                  <Field label={t("password")}>
                    <div className="flex gap-2">
                      <Input type="text" allow="noArabic" dir="ltr" required minLength={10} value={value("password") as string} onChange={(e) => set("password", e.target.value)} />
                      <Button type="button" variant="outline" size="icon" aria-label={t("generate")} onClick={() => set("password", generatePassword())}><Wand2 className="h-4 w-4" /></Button>
                    </div>
                  </Field>
                  <div className="flex items-end pb-2">
                    <Checkbox label={t("mustChangeAtNextLogin")} checked={value("must_change_password", true) as boolean}
                      onChange={(e) => set("must_change_password", e.target.checked)} />
                  </div>
                </>
              )}
              <RolePicker level={level} accessRole={(value("access_role") as string) || null}
                roles={customRoles} levels={levels.map((l) => ({ value: l }))}
                onChange={(role, accessRole) => setForm((f) => ({ ...f, user_role: role, access_role: accessRole ?? "" }))} />
              <div className="space-y-2 sm:col-span-2 lg:col-span-3">
                <div className="flex flex-wrap gap-x-6 gap-y-2">
                  <Checkbox label={t("appAccessLabel")} checked={value("app_access", true) as boolean} onChange={(e) => set("app_access", e.target.checked)} />
                  <Checkbox label={t("webAccessLabel")} checked={value("web_access", suggestedWeb) as boolean} onChange={(e) => set("web_access", e.target.checked)} />
                </div>
                <p className="text-xs text-slate-500">{t("signInChoiceHint")}</p>
              </div>
            </FormSection>
          )}

          {!isNew && employee && can("users.accounts.manage") && (employee.app_enabled || employee.web_enabled) && (
            <FormSection icon={KeyRound} title={t("ef_signInAccount")}>
              <div className="space-y-3 sm:col-span-2 lg:col-span-3">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  {employee.phone_state === "BOUND" && <span className="rounded-md bg-emerald-500/10 px-2 py-0.5 text-emerald-300">{t("phoneBound")}</span>}
                  {employee.phone_state === "WAITING" && <span className="rounded-md bg-amber-500/10 px-2 py-0.5 text-amber-300">{t("phoneNotBound")}</span>}
                  <span className="text-xs text-slate-500">{t("lastLogin")}: {employee.last_login ? formatDate(employee.last_login) : t("never")}</span>
                  <span className="text-xs text-slate-500">· {t("signInWith", { code: employee.employee_code })}</span>
                </div>
                <p className="text-xs text-slate-500">{t("onePasswordHint")}</p>
                {employee.app_enabled && (
                  <Checkbox label={t("multiDeviceLabel")} info={t("multiDeviceHint")} checked={multiDevice}
                    onChange={(e) => { setMultiDevice(e.target.checked); usersService.save({ id: employee.user, multi_device: e.target.checked })
                      .then(() => qc.invalidateQueries({ queryKey: ["employees"] })).catch((err) => { setMultiDevice(!e.target.checked); setError(apiErrorMessage(err)); }); }} />
                )}
                <div className="flex flex-wrap gap-2">
                  {employee.app_enabled && (
                    <Button type="button" size="sm" variant="outline" onClick={() => setActivating(true)}>
                      <Smartphone className="h-4 w-4" /> {t(employee.phone_state === "BOUND" ? "changePhone" : "deviceCodeTitle")}
                    </Button>
                  )}
                  <Button type="button" size="sm" variant="ghost" onClick={() => setResetting(true)}>
                    <KeyRound className="h-4 w-4" /> {t("resetPassword")}
                  </Button>
                </div>
              </div>
            </FormSection>
          )}

          <FormSection icon={Briefcase} title={t("ef_job")}>
            <Field label={t("code")} info={t("codeInfo")}
              hint={isNew ? t("codeAutoHint") : chosenUnit && chosenUnit.id !== source.department ? t("codePrefixChanges") : undefined}>
              <Input readOnly tabIndex={-1} dir="ltr" value={codePreview} placeholder="—"
                className="cursor-default font-mono text-violet-300 focus:ring-0" />
            </Field>
            <div className="space-y-1.5">
              <Field label={t("designation")} info={titleLocked ? t("designationLockedInfo") : undefined}>
                <Select required={isNew} disabled={titleLocked} value={value("designation") as string} onChange={(e) => {
                  const picked = designations?.results.find((d) => d.id === e.target.value);
                  // a new employee starts at the bottom of the title's pay band (HR changes it freely)
                  setForm((f) => ({
                    ...f, designation: e.target.value,
                    ...(isNew && sensitive && !f.base_salary && picked?.grade_salary_min ? { base_salary: String(Number(picked.grade_salary_min)) } : {}),
                  }));
                }}>
                  {/* empty = no job assigned (its job was deleted); a new hire must pick one */}
                  <option value="">{tStructure("noJobAssigned")}</option>
                  <TitleOptions designations={designations?.results ?? []} />
                </Select>
              </Field>
              {job ? <TitleSummary designation={job} />
                : !isNew && <p className="text-xs text-amber-400">{tStructure("noJobAssignedHint")}</p>}
            </div>
            <Field label={t("reportsTo")} hint={t("reportsToHint")}>
              <Select value={(value("reports_to") as string) ?? ""} onChange={(e) => set("reports_to", e.target.value)}>
                <option value="">—</option>
                {managers?.results.filter((m) => m.id !== employee?.id).map((m) => <option key={m.id} value={m.id}>{m.full_name}</option>)}
              </Select>
            </Field>
            {date("date_of_joining", t("joined"), true)}
            {!isNew && date("date_of_leaving", t("dateOfLeaving"))}
            <Field label={t("status")}>
              <Select value={value("employment_status", "ACTIVE") as string} onChange={(e) => set("employment_status", e.target.value)}>
                {EMPLOYMENT_STATUSES.map((s) => <option key={s} value={s}>{tStatus(s)}</option>)}
              </Select>
            </Field>
            <Field label={t("employmentType")}>
              <Select value={value("employment_type", "FULL_TIME") as string} onChange={(e) => set("employment_type", e.target.value)}>
                {EMPLOYMENT_TYPES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
              </Select>
            </Field>
            {/* the place in the organization: the unit, and member or head of it */}
            <div className="space-y-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 sm:col-span-2 lg:col-span-3">
              <p className="flex items-center gap-2 text-sm font-semibold text-slate-200"><Network className="h-4 w-4 text-violet-400" /> {t("placementTitle")}</p>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label={t("orgUnit")}
                  hint={(() => {
                    const hidden = allUnits.filter((d) => !d.is_active).length;
                    return hidden ? t("inactiveUnitsHidden", { n: hidden }) : undefined;
                  })()}>
                  <Select required value={value("department") as string} onChange={(e) => {
                    const next = e.target.value;
                    // head or member is decided again for the new unit
                    setForm((f) => {
                      const rest = { ...f };
                      delete rest.make_head;
                      return { ...rest, department: next };
                    });
                  }}>
                    <option value="">—</option>
                    {unitRows.map(({ unit, depth }) => (
                      <option key={unit.id} value={unit.id}>{"\u2003".repeat(depth)}{tStructure(`kind_${unit.kind}`)} · {unit.name}</option>
                    ))}
                  </Select>
                </Field>
                {chosenUnit && (
                  <div className="space-y-1.5">
                    <span className="block text-sm font-medium text-slate-300">{t("placementRole")}</span>
                    <div role="radiogroup" aria-label={t("placementRole")} className="grid h-10 grid-cols-2 gap-1 rounded-lg border border-white/10 bg-white/5 p-1">
                      {[false, true].map((head) => (
                        <button key={String(head)} type="button" role="radio" aria-checked={isHead === head} onClick={() => set("make_head", head)}
                          className={cn("rounded-md px-3 text-sm font-medium transition-colors",
                            isHead === head ? "bg-violet-600 text-white shadow on-accent" : "text-slate-400 hover:bg-white/[0.04] hover:text-white")}>
                          {head ? tStructure(`head_${chosenUnit.kind}`) : t("unitMember")}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
              {chosenUnit && (
                <div className="space-y-1 text-xs">
                  <p className="text-slate-400">{unitPath.map((u) => u.name).join(" › ")}</p>
                  {isHead ? (
                    <p className={otherHead ? "text-amber-400" : "text-slate-500"}>
                      {otherHead ? `${t("makeHeadReplaces", { name: otherHead })} ` : ""}{t("makeHeadHint")}
                    </p>
                  ) : (
                    <p className="text-slate-500">
                      {chosenUnit.head_name ? t("unitHeadIs", { role: tStructure(`head_${chosenUnit.kind}`), name: chosenUnit.head_name }) : t("unitHasNoHead")}
                    </p>
                  )}
                </div>
              )}
              {!isNew && headsElsewhere.length > 0 && (
                <p className="flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
                  {t("alsoHeads")}
                  {headsElsewhere.map((u) => (
                    <span key={u.id} className="rounded-md bg-violet-500/10 px-2 py-0.5 text-violet-200">{tStructure(`kind_${u.kind}`)} · {u.name}</span>
                  ))}
                </p>
              )}
            </div>
          </FormSection>

          {showPay && (
            <FormSection icon={Wallet} title={t("ef_pay")}>
              {sensitive && (
                <div className="space-y-1.5">
                  {text("base_salary", t("baseSalary"), "number")}
                  {outsideBand
                    ? <p className="flex items-center gap-1 text-xs text-amber-400"><AlertTriangle className="h-3.5 w-3.5 shrink-0" /> {tStructure("salaryOutsideBand", { level: job?.grade_name ?? "", band })}</p>
                    : band && <p className="text-xs text-slate-500">{tStructure("payBand")}: <span dir="ltr">{band}</span></p>}
                </div>
              )}
              {sensitive && text("insurable_wage", t("insurableWage"), "number")}
              {can("payroll.policies.manage") && <Field label={t("payrollPolicy")}>
                <Select value={(value("payroll_policy") as string) ?? ""} onChange={(e) => set("payroll_policy", e.target.value)}>
                  <option value="">{t("defaultPolicyOption", { name: policies?.results.find((p) => p.is_default)?.name ?? "" })}</option>
                  {policies?.results.filter((p) => !p.is_default && p.is_active).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </Select>
              </Field>}
              {sensitive && text("bank_name", t("bankName"))}
              {sensitive && text("bank_account_number", t("bankAccount"))}
              {sensitive && (
                <div className="flex flex-wrap items-end gap-x-6 gap-y-2 pb-2">
                  <Checkbox label={t("socialInsurance")} checked={Boolean(value("is_insured", false))} onChange={(e) => set("is_insured", e.target.checked)} />
                  <Checkbox label={t("taxExempt")} checked={Boolean(value("is_tax_exempt", false))} onChange={(e) => set("is_tax_exempt", e.target.checked)} />
                </div>
              )}
            </FormSection>
          )}

          <FormSection icon={Clock} title={t("ef_attendance")}>
            <Field label={t("shift")}>
              <Select value={(value("shift") as string) ?? ""} onChange={(e) => set("shift", e.target.value)}>
                <option value="">{t("defaultShift")}</option>
                {shifts?.results.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </Select>
            </Field>
            {text("biometric_id", t("biometricId"))}
            <div className="flex flex-wrap items-end gap-x-6 gap-y-2 pb-2">
              <Checkbox label={t("remotePunch")} checked={Boolean(value("remote_punch_allowed", false))} onChange={(e) => set("remote_punch_allowed", e.target.checked)} />
              <Checkbox label={t("attendanceExempt")} checked={Boolean(value("attendance_exempt", false))} onChange={(e) => set("attendance_exempt", e.target.checked)} />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <Field label={t("allowedLocations")} hint={t("allowedLocationsHint")}>
                <div className="flex flex-wrap gap-3 rounded-lg border border-white/10 p-3">
                  {locations?.results.length ? (
                    locations.results.map((l) => (
                      <Checkbox
                        key={l.id}
                        label={l.name}
                        checked={selectedLocations.includes(l.id)}
                        onChange={(e) => set("work_locations", e.target.checked ? [...selectedLocations, l.id] : selectedLocations.filter((x) => x !== l.id))}
                      />
                    ))
                  ) : (
                    <span className="text-xs text-slate-500">{t("noLocationsYet")}</span>
                  )}
                </div>
              </Field>
            </div>
          </FormSection>

          <div className="sticky -bottom-6 -mx-6 border-t border-white/[0.06] bg-slate-900 px-6 py-4">
            <Button type="submit" className="w-full" disabled={mutation.isPending || duplicates}>{t("save")}</Button>
          </div>
        </form>
        {showPerms && (
          <Dialog open onOpenChange={(o) => !o && setShowPerms(false)}>
            <DialogContent className="max-w-3xl" title={t("ef_permissionsTitle")}
              description={roleName}>
              <EffectivePermissions level={level} accessRole={(value("access_role") as string) || null} title={false} />
            </DialogContent>
          </Dialog>
        )}
      </DialogContent>
    </Dialog>
  );
}

/** A titled group of fields in the employee form. */
function FormSection({ icon: Icon, title, action, children }: { icon: LucideIcon; title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-white/[0.06] bg-white/[0.02] p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center gap-2.5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/15 text-violet-400"><Icon className="h-4 w-4" /></span>
        <h3 className="text-sm font-semibold text-white">{title}</h3>
        {action && <div className="ms-auto">{action}</div>}
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
    </section>
  );
}
