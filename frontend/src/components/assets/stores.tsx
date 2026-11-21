"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Pencil, Plus, Trash2, Warehouse } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError, Select } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { apiErrorMessage } from "@/lib/api-error";
import type { Asset, AssetStore } from "@/types";

const refreshKeys = ["asset-stores", "assets", "asset-summary"];

/** The company's stores: add, rename, stop using (a store holding items can't be deleted). */
export function StoresDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["asset-stores"], queryFn: orgService.assetStores });
  const [form, setForm] = useState<Partial<AssetStore> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const refresh = () => refreshKeys.forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const save = useMutation({
    mutationFn: () => orgService.saveAssetStore(form!),
    onSuccess: () => { setForm(null); setError(null); refresh(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: orgService.deleteAssetStore,
    onSuccess: () => { setError(null); refresh(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" title={t("cu_stores")} description={t("cu_storesHelp")}>
        <div className="space-y-4">
          <FormError message={error} />
          <ul className="space-y-2">
            {data?.results.map((s) => (
              <li key={s.id} className="flex items-center gap-3 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2.5">
                <Warehouse className="h-4 w-4 shrink-0 text-slate-400" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-white">{s.name} {!s.is_active && <Badge variant="neutral">{t("cu_storeInactive")}</Badge>}</p>
                  {s.location && <p className="truncate text-xs text-slate-500">{s.location}</p>}
                </div>
                <span className="shrink-0 text-xs text-slate-400">{t("cu_storeItems", { count: s.item_count })}</span>
                <Button variant="ghost" size="icon" aria-label={t("edit")} onClick={() => setForm(s)}><Pencil className="h-4 w-4" /></Button>
                <Button variant="ghost" size="icon" aria-label={t("delete")} className="hover:text-red-400"
                  onClick={() => window.confirm(`${t("delete")} «${s.name}»؟`) && remove.mutate(s.id)}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </li>
            ))}
          </ul>
          {form ? (
            <form className="space-y-3 rounded-lg border border-violet-500/20 bg-violet-500/[0.05] p-3" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={t("cu_storeName")}><Input required value={form.name ?? ""} placeholder={t("cu_storeNamePh")} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
                <Field label={t("cu_storeLocation")}><Input value={form.location ?? ""} placeholder={t("cu_storeLocationPh")} onChange={(e) => setForm({ ...form, location: e.target.value })} /></Field>
              </div>
              {form.id && <Checkbox label={t("active")} checked={form.is_active ?? true} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />}
              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setForm(null)}>{t("cancel")}</Button>
                <Button type="submit" disabled={save.isPending}>{t("save")}</Button>
              </div>
            </form>
          ) : (
            <Button variant="outline" className="w-full" onClick={() => setForm({ is_active: true })}><Plus className="h-4 w-4" /> {t("cu_addStore")}</Button>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** Inside the stores: move an item to another store and/or set it available, in maintenance or retired. */
export function StockDialog({ asset, onClose }: { asset: Asset; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data: stores } = useQuery({ queryKey: ["asset-stores"], queryFn: orgService.assetStores });
  const [form, setForm] = useState({ store: asset.store ?? "", status: asset.status });
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => orgService.stockAsset(asset.id, form),
    onSuccess: () => { refreshKeys.forEach((k) => qc.invalidateQueries({ queryKey: [k] })); onClose(); },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`${t("cu_moveTitle")} · ${asset.asset_tag}`} description={t("cu_moveHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <FormError message={error} />
          <Field label={t("cu_store")}>
            <Select required value={form.store} onChange={(e) => setForm({ ...form, store: e.target.value })}>
              {(stores?.results ?? []).filter((s) => s.is_active || s.id === asset.store).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </Field>
          <Field label={t("status")}>
            <Select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as Asset["status"] })}>
              {(["AVAILABLE", "IN_MAINTENANCE", "RETIRED"] as const).map((s) => <option key={s} value={s}>{t(`cu_status_${s}`)}</option>)}
            </Select>
          </Field>
          <Button type="submit" className="w-full" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
