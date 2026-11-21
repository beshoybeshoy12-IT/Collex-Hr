"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Banknote, Hash, Laptop, Pencil, Plus, Tags, Trash2, X } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select, Textarea } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";
import { cn } from "@/lib/utils";
import type { AssetCategory, CustodyKind, SpecField } from "@/types";

const KINDS: CustodyKind[] = ["ITEM", "CASH"];
const FIELD_TYPES: SpecField["type"][] = ["text", "number", "date"];
export const KIND_ICON = { ITEM: Laptop, CASH: Banknote } as const;
export const KIND_BADGE = { ITEM: "info", CASH: "warning" } as const;

/** A stable key for a new spec field (values are stored under it, so renaming the label keeps them). */
const newKey = () => `f_${Math.random().toString(36).slice(2, 8)}`;

/** Custody categories: what kind each is, its code prefix, and the details its custody carries. */
export function CategoriesTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Partial<AssetCategory> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["asset-categories"], queryFn: orgService.assetCategories });
  const remove = useMutation({
    mutationFn: orgService.deleteAssetCategory,
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ["asset-categories"] }); },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={Tags}
        title={t("cu_categories")}
        description={t("cu_categoriesHelp")}
        actions={<Button onClick={() => setEditing({ kind: "ITEM", requires_serial: true, fields: [] })}><Plus className="h-4 w-4" /> {t("cu_addCategory")}</Button>}
      />
      <FormError message={error} />
      {isLoading ? (
        <LoadingRows />
      ) : !data?.results.length ? (
        <EmptyState message={t("cu_noCategories")} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.results.map((c) => {
            const Icon = KIND_ICON[c.kind];
            return (
              <Card key={c.id}>
                <CardContent className="space-y-3 p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/[0.06]"><Icon className="h-4 w-4 text-slate-300" /></span>
                      <div className="min-w-0">
                        <p className="truncate font-medium text-white">{c.name}</p>
                        <Badge variant={KIND_BADGE[c.kind]}>{t(`cu_kind_${c.kind}`)}</Badge>
                      </div>
                    </div>
                    <div className="flex shrink-0 gap-1">
                      <Button variant="ghost" size="icon" aria-label={t("edit")} onClick={() => setEditing(c)}><Pencil className="h-4 w-4" /></Button>
                      <Button variant="ghost" size="icon" aria-label={t("delete")} className="hover:text-red-400"
                        onClick={() => window.confirm(`${t("delete")} «${c.name}»؟`) && remove.mutate(c.id)}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="inline-flex items-center gap-1 rounded-full bg-white/[0.05] px-2.5 py-1 font-mono text-slate-300" dir="ltr"><Hash className="h-3 w-3" />{c.next_code}</span>
                    <span className="rounded-full bg-white/[0.05] px-2.5 py-1 text-slate-300">{t("cu_count", { count: c.asset_count })}</span>
                    {c.requires_serial && <span className="rounded-full bg-white/[0.05] px-2.5 py-1 text-slate-300">{t("cu_requiresSerial")}</span>}
                  </div>
                  {c.fields.length > 0 && (
                    <p className="text-xs text-slate-500">{t("cu_specs")}: {c.fields.map((f) => f.label).join("، ")}</p>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
      {editing && <CategoryDialog category={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function CategoryDialog({ category, onClose }: { category: Partial<AssetCategory>; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState<Partial<AssetCategory>>(category);
  const [error, setError] = useState<string | null>(null);
  const issued = Boolean(category.asset_count);
  const fields = form.fields ?? [];
  const setField = (i: number, patch: Partial<SpecField>) => setForm({ ...form, fields: fields.map((f, j) => (j === i ? { ...f, ...patch } : f)) });
  const prefix = (form.code_prefix ?? "").toUpperCase() || "PC";

  const save = useMutation({
    mutationFn: () => orgService.saveAssetCategory(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["asset-categories"] });
      qc.invalidateQueries({ queryKey: ["assets"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={category.id ? t("cu_editCategory") : t("cu_addCategory")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <div className="grid grid-cols-2 gap-2">
            {KINDS.map((k) => {
              const Icon = KIND_ICON[k];
              return (
                <button key={k} type="button" disabled={issued && k !== category.kind}
                  onClick={() => setForm({ ...form, kind: k, requires_serial: k === "CASH" ? false : form.requires_serial })}
                  className={cn("rounded-xl border p-3 text-start transition-colors disabled:opacity-40",
                    form.kind === k ? "border-violet-500/60 bg-violet-500/10" : "border-white/10 hover:bg-white/[0.04]")}>
                  <p className="flex items-center gap-2 text-sm font-medium text-white"><Icon className="h-4 w-4" /> {t(`cu_kind_${k}`)}</p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-400">{t(`cu_kindHint_${k}`)}</p>
                </button>
              );
            })}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("cu_categoryName")}>
              <Input required value={form.name ?? ""} placeholder={t(form.kind === "CASH" ? "cu_categoryNameCashPh" : "cu_categoryNamePh")} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label={t("cu_codePrefix")} hint={t("cu_codePrefixHint", { example: `⁦${prefix}-0001⁩` })}>
              <Input required dir="ltr" maxLength={10} disabled={issued} value={form.code_prefix ?? ""} placeholder={form.kind === "CASH" ? "CASH" : "PC"}
                onChange={(e) => setForm({ ...form, code_prefix: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, "") })} />
            </Field>
          </div>
          {form.kind === "ITEM" && (
            <div className="space-y-1">
              <Checkbox label={t("cu_requiresSerial")} checked={Boolean(form.requires_serial)} onChange={(e) => setForm({ ...form, requires_serial: e.target.checked })} />
              <p className="ps-6 text-xs text-slate-500">{t("cu_requiresSerialHint")}</p>
            </div>
          )}

          <div className="space-y-2 rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-sm font-medium text-white">{t("cu_specs")}</p>
                <p className="text-xs text-slate-500">{t(form.kind === "CASH" ? "cu_specsHintCash" : "cu_specsHint")}</p>
              </div>
              <Button type="button" size="sm" variant="outline" onClick={() => setForm({ ...form, fields: [...fields, { key: newKey(), label: "", type: "text", required: false }] })}>
                <Plus className="h-3.5 w-3.5" /> {t("cu_addField")}
              </Button>
            </div>
            {fields.map((f, i) => (
              <div key={f.key} className="flex flex-wrap items-center gap-2">
                <Input className="min-w-40 flex-1" required placeholder={t("cu_fieldName")} value={f.label} onChange={(e) => setField(i, { label: e.target.value })} />
                <Select className="w-28" aria-label={t("cu_fieldType")} value={f.type} onChange={(e) => setField(i, { type: e.target.value as SpecField["type"] })}>
                  {FIELD_TYPES.map((ft) => <option key={ft} value={ft}>{t(`cu_ft_${ft}`)}</option>)}
                </Select>
                <Checkbox label={t("cu_fieldRequired")} checked={f.required} onChange={(e) => setField(i, { required: e.target.checked })} />
                <Button type="button" variant="ghost" size="icon" aria-label={t("cu_removeField")} onClick={() => setForm({ ...form, fields: fields.filter((_, j) => j !== i) })}>
                  <X className="h-4 w-4" />
                </Button>
              </div>
            ))}
          </div>
          <Field label={t("description")}><Textarea rows={2} value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
