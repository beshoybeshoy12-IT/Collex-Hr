"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Layers, ListPlus, Pencil, Plus, Trash2, UserPlus, Users } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { emptyTargets, TargetPicker, toTargets, type TargetSelection } from "@/components/common/target-picker";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select } from "@/components/ui/form";
import { payrollService } from "@/services/payroll";
import { apiErrorMessage } from "@/lib/api-error";
import { formatCurrency, num } from "@/lib/utils";
import type { ComponentType, SalaryComponent, SalaryStructure, StructureComponent } from "@/types";

const TYPE_VARIANT = { EARNING: "success", DEDUCTION: "danger", TAX: "warning" } as const;
const todayIso = () => new Date().toLocaleDateString("en-CA");

function componentValue(c: SalaryComponent, t: ReturnType<typeof useTranslations<"App">>) {
  return c.calculation_method === "PERCENTAGE"
    ? t("percentOfBasic", { pct: num(c.percentage_of_base) })
    : formatCurrency(c.default_amount);
}

/** مفردات المرتب: allowances / deductions, and grade structures that bundle them. */
export function ElementsTab() {
  return (
    <div className="space-y-8">
      <ComponentsSection />
      <StructuresSection />
    </div>
  );
}

// ─── Components (allowances / deductions) ─────────────────────────────────────

function ComponentsSection() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Partial<SalaryComponent> | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["salary-components"], queryFn: payrollService.components });
  const remove = useMutation({
    mutationFn: payrollService.deleteComponent,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["salary-components"] }),
  });
  const groups: ComponentType[] = ["EARNING", "DEDUCTION", "TAX"];

  return (
    <div className="space-y-4">
      <SectionHeader
        icon={ListPlus}
        title={t("salaryComponents")}
        description={t("salaryComponentsHelp")}
        actions={
          <Button onClick={() => setEditing({ component_type: "EARNING", calculation_method: "FIXED", default_amount: "0", percentage_of_base: "0", is_taxable: true, is_active: true })}>
            <Plus className="h-4 w-4" /> {t("addComponent")}
          </Button>
        }
      />
      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("noComponents")} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          {groups.map((type) => {
            const rows = data.results.filter((c) => c.component_type === type);
            return (
              <Card key={type}>
                <CardContent className="space-y-3 p-4">
                  <div className="flex items-center justify-between">
                    <p className="font-semibold text-white">{t(`componentType_${type}`)}</p>
                    <Badge variant={TYPE_VARIANT[type]}>{rows.length}</Badge>
                  </div>
                  {rows.length ? (
                    <div className="divide-y divide-white/[0.04]">
                      {rows.map((c) => (
                        <div key={c.id} className={`flex items-center gap-2 py-2 ${c.is_active ? "" : "opacity-50"}`}>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm text-slate-200">{c.name} <span className="text-xs text-slate-500">· {c.code}</span></p>
                            <p className="text-xs text-slate-500">
                              {componentValue(c, t)}
                              {type === "EARNING" && !c.is_taxable ? ` · ${t("nonTaxable")}` : ""}
                            </p>
                          </div>
                          <Button variant="ghost" size="icon" onClick={() => setEditing(c)} aria-label={t("edit")}><Pencil className="h-3.5 w-3.5" /></Button>
                          <Button variant="ghost" size="icon" className="hover:text-red-400" aria-label={t("delete")} onClick={() => window.confirm(t("confirmDelete")) && remove.mutate(c.id)}>
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="py-3 text-center text-xs text-slate-500">—</p>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
      {editing && <ComponentDialog value={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function ComponentDialog({ value, onClose }: { value: Partial<SalaryComponent>; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState(value);
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => payrollService.saveComponent(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["salary-components"] });
      qc.invalidateQueries({ queryKey: ["salary-structures"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={form.id ? t("editComponent") : t("addComponent")} description={t("componentHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("name")}><Input required value={form.name ?? ""} placeholder={t("componentNamePlaceholder")} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label={t("code")}><Input required dir="ltr" value={form.code ?? ""} placeholder="TRANS" onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} /></Field>
            <Field label={t("componentKind")}>
              <Select value={form.component_type} onChange={(e) => setForm({ ...form, component_type: e.target.value as ComponentType })}>
                <option value="EARNING">{t("componentType_EARNING")}</option>
                <option value="DEDUCTION">{t("componentType_DEDUCTION")}</option>
                <option value="TAX">{t("componentType_TAX")}</option>
              </Select>
            </Field>
            <Field label={t("calculation")}>
              <Select value={form.calculation_method} onChange={(e) => setForm({ ...form, calculation_method: e.target.value as SalaryComponent["calculation_method"] })}>
                <option value="FIXED">{t("fixedAmount")}</option>
                <option value="PERCENTAGE">{t("percentOfBasicLabel")}</option>
              </Select>
            </Field>
            {form.calculation_method === "PERCENTAGE" ? (
              <Field label={t("percentage")}><Input type="number" step="any" min={0} value={String(form.percentage_of_base ?? "")} onChange={(e) => setForm({ ...form, percentage_of_base: e.target.value })} /></Field>
            ) : (
              <Field label={t("amount")}><Input type="number" step="any" min={0} value={String(form.default_amount ?? "")} onChange={(e) => setForm({ ...form, default_amount: e.target.value })} /></Field>
            )}
          </div>
          <div className="flex flex-wrap gap-6">
            {form.component_type === "EARNING" && (
              <Checkbox label={t("taxable")} checked={form.is_taxable ?? true} onChange={(e) => setForm({ ...form, is_taxable: e.target.checked })} />
            )}
            <Checkbox label={t("active")} checked={form.is_active ?? true} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          </div>
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ─── Structures (grades) ──────────────────────────────────────────────────────

function StructuresSection() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Partial<SalaryStructure> | null>(null);
  const [assigning, setAssigning] = useState<SalaryStructure | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["salary-structures"], queryFn: payrollService.structures });
  const remove = useMutation({
    mutationFn: payrollService.deleteStructure,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["salary-structures"] }),
  });

  return (
    <div className="space-y-4">
      <SectionHeader
        icon={Layers}
        title={t("salaryStructures")}
        description={t("salaryStructuresHelp")}
        actions={<Button onClick={() => setEditing({ base_salary: "0", is_active: true, structure_components: [] })}><Plus className="h-4 w-4" /> {t("addStructure")}</Button>}
      />
      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("noStructures")} />
      ) : (
        <div className="grid gap-5 lg:grid-cols-2 2xl:grid-cols-3">
          {data.results.map((s) => (
            <Card key={s.id} className={s.is_active ? "" : "opacity-60"}>
              <CardContent className="flex h-full flex-col gap-3 p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-white">{s.name}</p>
                    {s.description && <p className="mt-0.5 line-clamp-2 text-xs text-slate-400">{s.description}</p>}
                  </div>
                  <span className="flex shrink-0 items-center gap-1 rounded-full bg-white/[0.05] px-2.5 py-1 text-xs text-slate-300">
                    <Users className="h-3.5 w-3.5" /> {s.employee_count}
                  </span>
                </div>
                <div className="space-y-1.5">
                  {s.structure_components.length ? (
                    s.structure_components.map((sc) => (
                      <div key={sc.id} className="flex items-center justify-between text-sm">
                        <span className="text-slate-300">{sc.component_name}</span>
                        <span className={sc.component_type === "EARNING" ? "text-emerald-400" : "text-red-300"}>
                          {sc.component_type === "EARNING" ? "+" : "−"}
                          {sc.override_amount != null
                            ? formatCurrency(sc.override_amount)
                            : sc.override_percentage != null
                              ? `${num(sc.override_percentage)}%`
                              : t("componentDefault")}
                        </span>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-slate-500">{t("noStructureComponents")}</p>
                  )}
                </div>
                <div className="mt-auto flex flex-wrap items-center gap-1 border-t border-white/[0.06] pt-3">
                  <Button variant="ghost" size="sm" onClick={() => setAssigning(s)}><UserPlus className="h-4 w-4" /> {t("assignEmployees")}</Button>
                  <Button variant="ghost" size="sm" onClick={() => setEditing(s)}><Pencil className="h-4 w-4" /> {t("edit")}</Button>
                  <Button variant="ghost" size="icon" className="ms-auto hover:bg-red-500/10 hover:text-red-400" aria-label={t("delete")} onClick={() => window.confirm(t("confirmDelete")) && remove.mutate(s.id)}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {editing && <StructureDialog value={editing} onClose={() => setEditing(null)} />}
      {assigning && <AssignStructureDialog structure={assigning} onClose={() => setAssigning(null)} />}
    </div>
  );
}

function StructureDialog({ value, onClose }: { value: Partial<SalaryStructure>; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState(value);
  const [error, setError] = useState<string | null>(null);
  const { data: components } = useQuery({ queryKey: ["salary-components"], queryFn: payrollService.components });
  const rows = form.structure_components ?? [];
  const setRow = (i: number, patch: Partial<StructureComponent>) =>
    setForm({ ...form, structure_components: rows.map((r, j) => (j === i ? { ...r, ...patch } : r)) });
  const unused = (components?.results ?? []).filter((c) => c.is_active && !rows.some((r) => r.component === c.id));

  const save = useMutation({
    mutationFn: () =>
      payrollService.saveStructure({
        id: form.id,
        name: form.name,
        description: form.description ?? "",
        base_salary: form.base_salary || "0",
        is_active: form.is_active,
        structure_components: rows.map((r) => ({
          component: r.component,
          override_amount: r.override_amount === "" || r.override_amount == null ? null : r.override_amount,
          override_percentage: r.override_percentage === "" || r.override_percentage == null ? null : r.override_percentage,
        })),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["salary-structures"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={form.id ? t("editStructure") : t("addStructure")} description={t("structureHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("name")}><Input required value={form.name ?? ""} placeholder={t("structureNamePlaceholder")} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label={t("referenceBasic")} hint={t("referenceBasicHint")}>
              <Input type="number" step="any" min={0} value={String(form.base_salary ?? "")} onChange={(e) => setForm({ ...form, base_salary: e.target.value })} />
            </Field>
          </div>
          <Field label={t("description")}><Input value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>

          <div className="space-y-2">
            <p className="text-sm font-medium text-slate-300">{t("structureElements")}</p>
            <div className="overflow-hidden rounded-lg border border-white/[0.06]">
              {rows.length ? (
                rows.map((r, i) => {
                  const c = components?.results.find((x) => x.id === r.component);
                  return (
                    <div key={r.component} className="grid grid-cols-[1fr_8rem_auto] items-center gap-3 border-b border-white/[0.04] px-3 py-2 last:border-b-0">
                      <div className="min-w-0">
                        <p className="truncate text-sm text-slate-200">{c?.name ?? r.component_name}</p>
                        <p className="text-xs text-slate-500">{c ? `${t(`componentType_${c.component_type}`)} · ${t("defaultValue")}: ${componentValue(c, t)}` : ""}</p>
                      </div>
                      {c?.calculation_method === "PERCENTAGE" ? (
                        <Input type="number" step="any" min={0} placeholder="%" value={String(r.override_percentage ?? "")} onChange={(e) => setRow(i, { override_percentage: e.target.value })} />
                      ) : (
                        <Input type="number" step="any" min={0} placeholder={t("amount")} value={String(r.override_amount ?? "")} onChange={(e) => setRow(i, { override_amount: e.target.value })} />
                      )}
                      <Button type="button" variant="ghost" size="icon" className="hover:text-red-400" aria-label={t("delete")} onClick={() => setForm({ ...form, structure_components: rows.filter((_, j) => j !== i) })}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  );
                })
              ) : (
                <p className="px-3 py-4 text-center text-xs text-slate-500">{t("noStructureComponents")}</p>
              )}
            </div>
            {!!unused.length && (
              <Select
                value=""
                onChange={(e) => e.target.value && setForm({ ...form, structure_components: [...rows, { component: e.target.value, override_amount: null, override_percentage: null }] })}
              >
                <option value="">{t("addElement")}</option>
                {unused.map((c) => <option key={c.id} value={c.id}>{c.name} ({t(`componentType_${c.component_type}`)})</option>)}
              </Select>
            )}
            <p className="text-xs text-slate-500">{t("overrideHint")}</p>
          </div>
          <Checkbox label={t("active")} checked={form.is_active ?? true} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function AssignStructureDialog({ structure, onClose }: { structure: SalaryStructure; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [targets, setTargets] = useState<TargetSelection>(emptyTargets);
  const [from, setFrom] = useState(todayIso());
  const [error, setError] = useState<string | null>(null);
  const assign = useMutation({
    mutationFn: () => payrollService.assignStructure(structure.id, { ...toTargets(targets), effective_from: from }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["salary-structures"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={t("assignStructureTitle", { name: structure.name })} description={t("assignStructureHint")}>
        <div className="space-y-4">
          <FormError message={error} />
          <Field label={t("effectiveFrom")}><DateInput required value={from} onChange={(v) => setFrom(v)} /></Field>
          <TargetPicker value={targets} onChange={setTargets} />
          <Button className="w-full" onClick={() => assign.mutate()} disabled={!targets.ids.size || assign.isPending}>{t("save")}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
