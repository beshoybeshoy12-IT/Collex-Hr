"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { FileText, ImageIcon, Paperclip, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateInput } from "@/components/ui/date-input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, FormError, Select, Textarea } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { employeeService } from "@/services/employees";
import { apiErrorMessage } from "@/lib/api-error";
import { cn, formatCurrency, formatDate } from "@/lib/utils";
import type { Asset, AssetCategory, AssetCondition, ShortageResolution } from "@/types";

export const CONDITIONS: AssetCondition[] = ["NEW", "USED", "GOOD", "FAIR", "DAMAGED", "DISPOSED"];
const todayIso = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in local time
const RESOLUTIONS: ShortageResolution[] = ["SALARY_DEDUCTION", "TASK_REWARD", "ACCOUNTS", "OTHER"];

// receipts: same limits as the server (photos are shrunk there)
const MAX_FILES = 5;
const MAX_PDF_MB = 5;
const MAX_IMAGE_MB = 10;
const ACCEPT = "image/jpeg,image/png,image/webp,application/pdf";
const fileSize = (bytes: number) => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);

function useRefresh() {
  const qc = useQueryClient();
  return () => {
    for (const key of ["assets", "asset-summary", "asset-categories", "asset-history", "asset-stores"]) qc.invalidateQueries({ queryKey: [key] });
  };
}

/** Add an item into a store, or edit it. The code comes from the category; the category decides serial and spec fields. */
export function AssetDialog({ asset, onClose }: { asset: Asset | null; onClose: () => void }) {
  const t = useTranslations("App");
  const refresh = useRefresh();
  const { data: categories } = useQuery({ queryKey: ["asset-categories"], queryFn: orgService.assetCategories });
  const { data: stores } = useQuery({ queryKey: ["asset-stores"], queryFn: orgService.assetStores });
  const [form, setForm] = useState<Partial<Asset>>(asset ?? { condition: "NEW", specs: {}, purchase_date: todayIso() });
  const [error, setError] = useState<string | null>(null);
  const itemCategories = (categories?.results ?? []).filter((c) => c.kind === "ITEM");
  const activeStores = (stores?.results ?? []).filter((x) => x.is_active || x.id === asset?.store);
  const category: AssetCategory | undefined = itemCategories.find((c) => c.id === form.category);
  const store = form.store ?? (activeStores.length === 1 ? activeStores[0].id : "");
  const specs = form.specs ?? {};

  const save = useMutation({
    mutationFn: () => orgService.saveAsset({ ...form, store, purchase_date: form.purchase_date || null, serial_number: form.serial_number || null }),
    onSuccess: () => { refresh(); onClose(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={asset ? `${t("cu_editAsset")} · ${asset.asset_tag}` : t("cu_addToStore")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          {categories && !itemCategories.length && <p className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-sm text-amber-300">{t("cu_noCategories")}</p>}
          {stores && !activeStores.length && <p className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-sm text-amber-300">{t("cu_noStores")}</p>}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("category")}>
              <Select required disabled={Boolean(asset)} value={form.category ?? ""} onChange={(e) => setForm({ ...form, category: e.target.value, specs: {} })}>
                <option value="">{t("cu_pickCategory")}</option>
                {itemCategories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
            <Field label={t("tag")} hint={t("cu_codeHint")}>
              <Input disabled dir="ltr" value={asset?.asset_tag ?? category?.next_code ?? "—"} className="font-mono" />
            </Field>
          </div>
          {category && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label={t("cu_name")}>
                  <Input required value={form.name ?? ""} placeholder={t("cu_namePh")} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                </Field>
                <Field label={category.requires_serial ? t("serialNumber") : `${t("serialNumber")} (${t("optional")})`} hint={t("cu_serialHint")}>
                  <Input required={category.requires_serial} dir="ltr" value={form.serial_number ?? ""} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} />
                </Field>
                {category.fields.map((f) => (
                  <Field key={f.key} label={f.required ? f.label : `${f.label} (${t("optional")})`}>
                    {f.type === "date" ? (
                      <DateInput required={f.required} value={specs[f.key] ?? ""} onChange={(v) => setForm({ ...form, specs: { ...specs, [f.key]: v } })} />
                    ) : (
                      <Input required={f.required} type={f.type === "number" ? "number" : "text"} step="any" value={specs[f.key] ?? ""}
                        onChange={(e) => setForm({ ...form, specs: { ...specs, [f.key]: e.target.value } })} />
                    )}
                  </Field>
                ))}
                {!asset && (
                  <Field label={t("cu_store")} hint={t("cu_storeHint")}>
                    <Select required value={store} onChange={(e) => setForm({ ...form, store: e.target.value })}>
                      <option value="">{t("cu_pickStore")}</option>
                      {activeStores.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
                    </Select>
                  </Field>
                )}
                <Field label={t("cost")}>
                  <Input type="number" min={0} step="0.01" value={String(form.purchase_cost ?? "")} onChange={(e) => setForm({ ...form, purchase_cost: e.target.value })} />
                </Field>
                <Field label={t("cu_hrReceivedDate")}><DateInput max={todayIso()} value={form.purchase_date ?? ""} onChange={(v) => setForm({ ...form, purchase_date: v })} /></Field>
                <Field label={t("condition")}>
                  <Select value={form.condition ?? "NEW"} onChange={(e) => setForm({ ...form, condition: e.target.value as AssetCondition })}>
                    {CONDITIONS.map((c) => <option key={c} value={c}>{t(`cu_cond_${c}`)}</option>)}
                  </Select>
                </Field>
              </div>
              <Field label={t("description")}><Textarea rows={2} value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
            </>
          )}
          <Button type="submit" className="w-full" disabled={save.isPending || !category || !store}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Pick one employee (current staff), with a search by name or code. */
function EmployeePicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const t = useTranslations("App");
  const [search, setSearch] = useState("");
  const { data: employees } = useQuery({
    queryKey: ["employees", "picker"],
    queryFn: () => employeeService.getEmployees({ page_size: 500, ordering: "user__first_name" }),
  });
  const q = search.trim().toLowerCase();
  const rows = (employees?.results ?? [])
    .filter((e) => !["TERMINATED", "RESIGNED"].includes(e.employment_status))
    .filter((e) => !q || `${e.full_name} ${e.employee_code} ${e.department_name ?? ""}`.toLowerCase().includes(q));
  return (
    <div className="space-y-2">
      <div className="relative">
        <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <Input className="ps-9" placeholder={t("searchEmployees")} value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <div className="max-h-48 space-y-0.5 overflow-y-auto rounded-lg border border-white/[0.06] bg-slate-950/40 p-1.5">
        {rows.length ? rows.map((e) => (
          <button key={e.id} type="button" onClick={() => onChange(e.id)}
            className={cn("flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-start", value === e.id ? "on-accent bg-violet-600 text-white" : "hover:bg-white/[0.06]")}>
            <span className="min-w-0 flex-1 truncate text-sm">{e.full_name}</span>
            <span className={cn("shrink-0 text-xs", value === e.id ? "text-white/80" : "text-slate-500")}>{e.employee_code}{e.department_name ? ` · ${e.department_name}` : ""}</span>
          </button>
        )) : <p className="py-3 text-center text-sm text-slate-500">{t("noMatches")}</p>}
      </div>
    </div>
  );
}

/**
 * Issue cash custody: a new cash custody (its own code) handed to one employee
 * in one step. It is closed for good by its settlement and stays as the record.
 */
export function CashIssueDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("App");
  const refresh = useRefresh();
  const { data: categories } = useQuery({ queryKey: ["asset-categories"], queryFn: orgService.assetCategories });
  const cashCategories = (categories?.results ?? []).filter((c) => c.kind === "CASH");
  const [form, setForm] = useState({ category: "", name: "", employee: "", assigned_date: todayIso(), amount: "", description: "", notes: "" });
  const [specs, setSpecs] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const category = cashCategories.find((c) => c.id === form.category) ?? (cashCategories.length === 1 ? cashCategories[0] : undefined);

  const save = useMutation({
    mutationFn: () => orgService.issueCash({ ...form, category: category!.id, specs }),
    onSuccess: () => { refresh(); onClose(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={t("cu_issueCash")} description={t("cu_issueCashHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          {categories && !cashCategories.length && <p className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-sm text-amber-300">{t("cu_noCashCategories")}</p>}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("category")}>
              <Select required value={category?.id ?? ""} onChange={(e) => { setForm({ ...form, category: e.target.value }); setSpecs({}); }}>
                <option value="">{t("cu_pickCategory")}</option>
                {cashCategories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
            <Field label={t("tag")} hint={t("cu_codeHint")}>
              <Input disabled dir="ltr" value={category?.next_code ?? "—"} className="font-mono" />
            </Field>
            <Field label={t("cu_purpose")}>
              <Input required value={form.name} placeholder={t("cu_purposePh")} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label={t("cu_amountHanded")}>
              <Input type="number" min={0.01} step="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
            </Field>
            <Field label={t("cu_handOverDate")}><DateInput required max={todayIso()} value={form.assigned_date} onChange={(v) => setForm({ ...form, assigned_date: v })} /></Field>
            {category?.fields.map((f) => (
              <Field key={f.key} label={f.required ? f.label : `${f.label} (${t("optional")})`}>
                {f.type === "date" ? (
                  <DateInput required={f.required} value={specs[f.key] ?? ""} onChange={(v) => setSpecs({ ...specs, [f.key]: v })} />
                ) : (
                  <Input required={f.required} type={f.type === "number" ? "number" : "text"} step="any" value={specs[f.key] ?? ""}
                    onChange={(e) => setSpecs({ ...specs, [f.key]: e.target.value })} />
                )}
              </Field>
            ))}
          </div>
          <Field label={t("employee")}><EmployeePicker value={form.employee} onChange={(id) => setForm({ ...form, employee: id })} /></Field>
          <Field label={t("note")}><Textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
          <Button type="submit" className="w-full" disabled={save.isPending || !category || !form.employee}>{t("cu_issueCash")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Hand an item to an employee from a date. */
export function HandoverDialog({ asset, onClose }: { asset: Asset; onClose: () => void }) {
  const t = useTranslations("App");
  const refresh = useRefresh();
  const cash = asset.kind === "CASH";
  const [form, setForm] = useState({
    employee: "", assigned_date: todayIso(), amount: cash ? String(Number(asset.purchase_cost) || "") : "",
    handover_condition: asset.condition, notes: "",
  });
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () => orgService.assignAsset({ asset: asset.id, ...form, ...(cash ? { handover_condition: undefined } : { amount: undefined }) }),
    onSuccess: () => { refresh(); onClose(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`${t("cu_handOver")} · ${asset.asset_tag}`} description={asset.name}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("employee")}><EmployeePicker value={form.employee} onChange={(id) => setForm({ ...form, employee: id })} /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("cu_handOverDate")}><DateInput required max={todayIso()} value={form.assigned_date} onChange={(v) => setForm({ ...form, assigned_date: v })} /></Field>
            {cash ? (
              <Field label={t("cu_amountHanded")}>
                <Input type="number" min={0.01} step="0.01" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
              </Field>
            ) : (
              <Field label={t("cu_conditionAtHandover")}>
                <Select value={form.handover_condition} onChange={(e) => setForm({ ...form, handover_condition: e.target.value as AssetCondition })}>
                  {CONDITIONS.filter((c) => c !== "DISPOSED").map((c) => <option key={c} value={c}>{t(`cu_cond_${c}`)}</option>)}
                </Select>
              </Field>
            )}
          </div>
          <Field label={t("note")}><Textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
          <Button type="submit" className="w-full" disabled={save.isPending || !form.employee}>{t("cu_handOver")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** An item comes back: date and its condition now. */
export function ReturnDialog({ asset, onClose }: { asset: Asset; onClose: () => void }) {
  const t = useTranslations("App");
  const refresh = useRefresh();
  const holder = asset.holder!;
  const { data: stores } = useQuery({ queryKey: ["asset-stores"], queryFn: orgService.assetStores });
  const [form, setForm] = useState({ returned_date: todayIso(), condition: asset.condition, store: "", notes: "" });
  const [error, setError] = useState<string | null>(null);
  const activeStores = (stores?.results ?? []).filter((x) => x.is_active);
  // the item is in no store while with the employee: HR picks one (preselected when there is only one)
  const store = form.store || (activeStores.length === 1 ? activeStores[0].id : "");
  const save = useMutation({
    mutationFn: () => orgService.returnAsset(holder.id, { ...form, store }),
    onSuccess: () => { refresh(); onClose(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`${t("cu_returnTitle")} · ${asset.asset_tag}`}
        description={t("cu_withSince", { name: holder.employee_name, date: formatDate(holder.assigned_date) })}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("cu_returnDate")}><DateInput required min={holder.assigned_date} max={todayIso()} value={form.returned_date} onChange={(v) => setForm({ ...form, returned_date: v })} /></Field>
            <Field label={t("cu_conditionNow")}>
              <Select value={form.condition} onChange={(e) => setForm({ ...form, condition: e.target.value as AssetCondition })}>
                {CONDITIONS.map((c) => <option key={c} value={c}>{t(`cu_cond_${c}`)}</option>)}
              </Select>
            </Field>
          </div>
          <Field label={t("cu_returnStore")}>
            <Select required value={store} onChange={(e) => setForm({ ...form, store: e.target.value })}>
              <option value="">{t("cu_pickStore")}</option>
              {activeStores.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </Select>
          </Field>
          {form.condition === "DISPOSED" && <p className="text-xs text-amber-400">{t("cu_disposedHint")}</p>}
          <Field label={t("note")}><Textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("cu_confirmReturn")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Cash is closed: what was spent (with receipts) and handed back; the rest is a shortage or owed to them. */
export function SettleDialog({ asset, onClose }: { asset: Asset; onClose: () => void }) {
  const t = useTranslations("App");
  const refresh = useRefresh();
  const holder = asset.holder!;
  const [form, setForm] = useState({
    settled_date: todayIso(), spent_amount: "", returned_amount: "",
    shortage_resolution: "" as ShortageResolution | "", shortage_reason: "", deduction_installments: 1,
  });
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const handed = Number(holder.amount ?? 0);
  const balance = handed - Number(form.spent_amount || 0) - Number(form.returned_amount || 0);
  const shortage = balance > 0.005;

  const addFiles = (picked: FileList | null) => {
    setError(null);
    const next = [...files];
    for (const f of Array.from(picked ?? [])) {
      const pdf = f.type === "application/pdf";
      if (!ACCEPT.split(",").includes(f.type)) return setError(t("cu_fileType", { name: f.name }));
      if (f.size > (pdf ? MAX_PDF_MB : MAX_IMAGE_MB) * 1024 * 1024) return setError(t("cu_fileTooBig", { name: f.name, max: pdf ? MAX_PDF_MB : MAX_IMAGE_MB }));
      if (next.length >= MAX_FILES) return setError(t("cu_tooManyFiles", { max: MAX_FILES }));
      next.push(f);
    }
    setFiles(next);
  };

  const save = useMutation({
    mutationFn: () =>
      orgService.settleAsset(holder.id, {
        settled_date: form.settled_date,
        spent_amount: form.spent_amount || "0",
        returned_amount: form.returned_amount || "0",
        ...(shortage ? {
          shortage_resolution: form.shortage_resolution,
          shortage_reason: form.shortage_reason,
          ...(form.shortage_resolution === "SALARY_DEDUCTION" ? { deduction_installments: form.deduction_installments } : {}),
        } : {}),
      }, files),
    onSuccess: () => { refresh(); onClose(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`${t("cu_settleTitle")} · ${asset.asset_tag}`}
        description={t("cu_withSince", { name: holder.employee_name, date: formatDate(holder.assigned_date) })}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <p className="rounded-lg bg-white/[0.04] p-3 text-sm text-slate-300">{t("cu_amountHanded")}: <span className="font-semibold text-white">{formatCurrency(handed)}</span></p>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label={t("cu_settleDate")}><DateInput required min={holder.assigned_date} max={todayIso()} value={form.settled_date} onChange={(v) => setForm({ ...form, settled_date: v })} /></Field>
            <Field label={t("cu_spent")}><Input type="number" min={0} step="0.01" placeholder="0" value={form.spent_amount} onChange={(e) => setForm({ ...form, spent_amount: e.target.value })} /></Field>
            <Field label={t("cu_returnedCash")}><Input type="number" min={0} step="0.01" placeholder="0" value={form.returned_amount} onChange={(e) => setForm({ ...form, returned_amount: e.target.value })} /></Field>
          </div>
          <p className={cn("rounded-lg border p-3 text-sm",
            balance > 0 ? "border-red-500/20 bg-red-500/10 text-red-300" : balance < 0 ? "border-sky-500/20 bg-sky-500/10 text-sky-300" : "border-emerald-500/20 bg-emerald-500/10 text-emerald-300")}>
            {balance > 0 ? t("cu_balanceDue", { amount: formatCurrency(balance) }) : balance < 0 ? t("cu_balanceOwed", { amount: formatCurrency(-balance) }) : t("cu_balanceZero")}
          </p>

          {shortage && (
            <div className="space-y-3 rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
              <p className="text-sm font-medium text-white">{t("cu_resolutionTitle")}</p>
              <div className="grid gap-2 sm:grid-cols-2">
                {RESOLUTIONS.map((r) => (
                  <label key={r} className={cn("flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors",
                    form.shortage_resolution === r ? "border-violet-500/60 bg-violet-500/10 text-white" : "border-white/10 text-slate-300 hover:bg-white/[0.04]")}>
                    <input type="radio" name="resolution" required className="accent-violet-600" checked={form.shortage_resolution === r}
                      onChange={() => setForm({ ...form, shortage_resolution: r })} />
                    {t(`cu_res_${r}`)}
                  </label>
                ))}
              </div>
              {form.shortage_resolution === "SALARY_DEDUCTION" && (
                <Field label={t("cu_installments")} hint={t("cu_installmentsHint", { amount: formatCurrency(balance / form.deduction_installments) })}>
                  <Select value={String(form.deduction_installments)} onChange={(e) => setForm({ ...form, deduction_installments: Number(e.target.value) })}>
                    {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{t("cu_months", { count: n })}</option>)}
                  </Select>
                </Field>
              )}
              {form.shortage_resolution && (
                <Field label={form.shortage_resolution === "OTHER" ? t("cu_reason") : `${t("cu_reason")} (${t("optional")})`}>
                  <Textarea rows={2} required={form.shortage_resolution === "OTHER"} value={form.shortage_reason}
                    onChange={(e) => setForm({ ...form, shortage_reason: e.target.value })} />
                </Field>
              )}
            </div>
          )}

          <div className="space-y-2">
            <p className="text-sm font-medium text-slate-300">{t("cu_receipts")}</p>
            <label className={cn("flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-white/15 px-3 py-3 text-sm text-slate-400 hover:bg-white/[0.03]",
              files.length >= MAX_FILES && "pointer-events-none opacity-50")}>
              <Paperclip className="h-4 w-4" /> {t("cu_addReceipts")}
              <input type="file" multiple accept={ACCEPT} className="hidden" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
            </label>
            <p className="text-xs text-slate-500">{t("cu_receiptsHint", { max: MAX_FILES, pdf: MAX_PDF_MB, image: MAX_IMAGE_MB })}</p>
            {files.map((f, i) => (
              <div key={`${f.name}-${i}`} className="flex items-center gap-2 rounded-md bg-white/[0.04] px-2 py-1.5 text-sm">
                {f.type === "application/pdf" ? <FileText className="h-4 w-4 text-red-300" /> : <ImageIcon className="h-4 w-4 text-sky-300" />}
                <span className="min-w-0 flex-1 truncate text-slate-200">{f.name}</span>
                <span className="shrink-0 text-xs text-slate-500" dir="ltr">{fileSize(f.size)}</span>
                <Button type="button" variant="ghost" size="icon" className="h-7 w-7" aria-label={t("delete")} onClick={() => setFiles(files.filter((_, j) => j !== i))}>
                  <X className="h-3.5 w-3.5" />
                </Button>
              </div>
            ))}
          </div>
          <Button type="submit" className="w-full" disabled={save.isPending || (shortage && !form.shortage_resolution)}>{t("cu_confirmSettle")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
