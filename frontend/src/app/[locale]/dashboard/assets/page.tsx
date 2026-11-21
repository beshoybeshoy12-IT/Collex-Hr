"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { AlertTriangle, ArrowLeftRight, Banknote, CheckCircle2, Package, Plus, Tags, Undo2, UserPlus, Users, Wallet, Warehouse, Wrench } from "lucide-react";
import { RoleGuard } from "@/components/auth/role-guard";
import { useAuth } from "@/hooks/use-auth";
import { PageHeader } from "@/components/common/page";
import { PdfButton } from "@/components/common/download-buttons";
import { PagedTable, type Column } from "@/components/common/paged-table";
import { StatCard } from "@/components/dashboard/stat-card";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/form";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CategoriesTab } from "@/components/assets/categories-tab";
import { AssetDialog, CashIssueDialog, HandoverDialog, ReturnDialog, SettleDialog } from "@/components/assets/custody-dialogs";
import { CustodyDetails, CustodyStatusBadge, type CustodyAction } from "@/components/assets/custody-details";
import { StockDialog, StoresDialog } from "@/components/assets/stores";
import { orgService } from "@/services/org";
import { formatCurrency, formatDate } from "@/lib/utils";
import type { Asset, AssetAssignment } from "@/types";

const PAGE_SIZE = 25;
const TABS = [
  { value: "store", icon: Warehouse, label: "cu_tabStore", perm: "assets.items.view" },
  { value: "employees", icon: Users, label: "cu_tabWithEmployees", perm: "assets.custody.view" },
  { value: "cash", icon: Banknote, label: "cu_tabCash", perm: "assets.cash.view" },
  { value: "movements", icon: ArrowLeftRight, label: "cu_tabMovements", perm: "assets.movements.view" },
  { value: "categories", icon: Tags, label: "cu_categories", perm: "assets.categories.manage" },
] as const;
const ASSETS_READ = TABS.map((x) => x.perm);
const TRIGGER = "gap-2 rounded-lg px-4 py-2 text-slate-400 hover:bg-white/[0.04] hover:text-slate-200 data-[state=active]:bg-violet-600 data-[state=active]:text-white data-[state=active]:on-accent";

type Open = { kind: CustodyAction; asset: Asset } | { kind: "details"; id: string } | { kind: "newItem" } | { kind: "issueCash" } | null;

/**
 * Custody (العُهد), in the shape of an asset register:
 *   store      the asset store: items in the company's stores (new ones are added here,
 *              returned ones come back here) — searchable, handed over from here
 *   employees  items with employees, returned into a store
 *   cash       cash advances — issued once to one employee, closed for good by the settlement
 *   movements  every handover, return and settlement, with dates
 *   categories what each kind of custody is and carries
 * Any row opens the custody's record (details, history, receipts).
 */
export default function AssetsPage() {
  const t = useTranslations("App");
  const { can } = useAuth();
  const tabs = TABS.filter((x) => can(x.perm));
  const wanted = useSearchParams().get("tab");
  const first = tabs.find((x) => x.value === wanted)?.value ?? tabs[0]?.value ?? "store";
  const shown = (v: string) => tabs.some((x) => x.value === v);
  const [open, setOpen] = useState<Open>(null);
  const act = (kind: CustodyAction, asset: Asset) => setOpen({ kind, asset });
  const details = (id: string) => setOpen({ kind: "details", id });

  return (
    <RoleGuard permissions={ASSETS_READ}>
      <div className="space-y-6">
        <PageHeader title={t("assets")} subtitle={t("assetsSubtitle")} icon={Package} />
        <Tabs defaultValue={first}>
          <div className="-mx-1 overflow-x-auto px-1 pb-1">
            <TabsList className="flex h-auto w-max justify-start gap-1 rounded-xl border border-white/[0.06] bg-slate-900/60 p-1.5">
              {tabs.map(({ value, icon: Icon, label }) => (
                <TabsTrigger key={value} value={value} className={TRIGGER}><Icon className="h-4 w-4" /> {t(label)}</TabsTrigger>
              ))}
            </TabsList>
          </div>
          {shown("store") && <TabsContent value="store" className="mt-5"><StoreTab onAdd={() => setOpen({ kind: "newItem" })} onAction={act} onOpen={details} /></TabsContent>}
          {shown("employees") && <TabsContent value="employees" className="mt-5"><WithEmployeesTab onAction={act} onOpen={details} /></TabsContent>}
          {shown("cash") && <TabsContent value="cash" className="mt-5"><CashTab onIssue={() => setOpen({ kind: "issueCash" })} onAction={act} onOpen={details} /></TabsContent>}
          {shown("movements") && <TabsContent value="movements" className="mt-5"><MovementsTab onOpen={details} /></TabsContent>}
          {shown("categories") && <TabsContent value="categories" className="mt-5"><CategoriesTab /></TabsContent>}
        </Tabs>
        {open?.kind === "details" && <CustodyDetails assetId={open.id} onAction={act} onClose={() => setOpen(null)} />}
        {open?.kind === "newItem" && <AssetDialog asset={null} onClose={() => setOpen(null)} />}
        {open?.kind === "issueCash" && <CashIssueDialog onClose={() => setOpen(null)} />}
        {open?.kind === "edit" && <AssetDialog asset={open.asset} onClose={() => setOpen(null)} />}
        {open?.kind === "handover" && <HandoverDialog asset={open.asset} onClose={() => setOpen(null)} />}
        {open?.kind === "return" && <ReturnDialog asset={open.asset} onClose={() => setOpen(null)} />}
        {open?.kind === "settle" && <SettleDialog asset={open.asset} onClose={() => setOpen(null)} />}
        {open?.kind === "stock" && <StockDialog asset={open.asset} onClose={() => setOpen(null)} />}
      </div>
    </RoleGuard>
  );
}

function useSummary() {
  return useQuery({ queryKey: ["asset-summary"], queryFn: orgService.assetSummary }).data;
}

/** Status filter options: only the statuses that exist, each with how many (plus the one selected). */
function StatusOptions({ counts, order, selected, labels = {} }: { counts?: Record<string, number>; order: string[]; selected: string; labels?: Record<string, string> }) {
  const t = useTranslations("App");
  return (
    <>
      {order.filter((x) => (counts?.[x] ?? 0) > 0 || x === selected).map((x) => (
        <option key={x} value={x}>{t(labels[x] ?? `cu_status_${x}`)} ({counts?.[x] ?? 0})</option>
      ))}
    </>
  );
}

/** Whether the employee's signed acknowledgment has been uploaded. */
function SignedBadge({ signed }: { signed: boolean }) {
  const t = useTranslations("App");
  return <Badge variant={signed ? "success" : "warning"} className="whitespace-nowrap">{t(signed ? "cu_signed" : "cu_unsigned")}</Badge>;
}

/** Clicking a row opens the record; buttons inside the row must not. */
const stop = (e: React.MouseEvent) => e.stopPropagation();

function Filters({ search, onSearch, children, action }: { search: string; onSearch: (v: string) => void; children?: React.ReactNode; action?: React.ReactNode }) {
  const t = useTranslations("App");
  return (
    <div className="flex flex-wrap gap-3">
      <Input className="min-w-60 flex-1" placeholder={t("cu_searchPh")} value={search} onChange={(e) => onSearch(e.target.value)} />
      {children}
      {action}
    </div>
  );
}

// ─── Asset store ──────────────────────────────────────────────────────────────

/** Items in the company's stores: added here, handed over from here, back here when returned. */
function StoreTab({ onAdd, onAction, onOpen }: { onAdd: () => void; onAction: (k: CustodyAction, a: Asset) => void; onOpen: (id: string) => void }) {
  const t = useTranslations("App");
  const { can } = useAuth();
  const s = useSummary();
  const [page, setPage] = useState(1);
  const [managing, setManaging] = useState(false);
  const [f, setF] = useState({ search: "", store: "", category: "", status: "" });
  const set = (patch: Partial<typeof f>) => { setF({ ...f, ...patch }); setPage(1); };
  const { data: categories } = useQuery({ queryKey: ["asset-categories"], queryFn: orgService.assetCategories });
  const { data: stores } = useQuery({ queryKey: ["asset-stores"], queryFn: orgService.assetStores });
  const { data, isLoading } = useQuery({
    queryKey: ["assets", "store", page, f],
    queryFn: () => orgService.assets({
      page, page_size: PAGE_SIZE, where: "store", search: f.search || undefined, store: f.store || undefined,
      category: f.category || undefined, status: f.status || undefined,
    }),
  });

  const columns: Column<Asset>[] = [
    { key: "tag", header: t("tag"), render: (a) => <span className="font-mono text-xs font-semibold text-violet-400" dir="ltr">{a.asset_tag}</span> },
    { key: "name", header: t("asset"), render: (a) => <span className="font-medium text-white">{a.name}</span> },
    { key: "serial", header: t("serialNumber"), render: (a) => (a.serial_number ? <bdi className="font-mono text-xs text-slate-300">{a.serial_number}</bdi> : "—") },
    { key: "cat", header: t("category"), render: (a) => a.category_name },
    { key: "store", header: t("cu_store"), render: (a) => <span className="text-slate-300">{a.store_name ?? "—"}</span> },
    { key: "cond", header: t("condition"), render: (a) => t(`cu_cond_${a.condition}`) },
    { key: "cost", header: t("cost"), render: (a) => <span className="whitespace-nowrap">{formatCurrency(a.purchase_cost)}</span> },
    { key: "status", header: t("status"), render: (a) => <CustodyStatusBadge status={a.status} /> },
    {
      key: "actions",
      header: "",
      render: (a) => (
        <div className="flex justify-end" onClick={stop}>
          {a.status === "AVAILABLE" && can("assets.custody.handover") && <Button size="sm" onClick={() => onAction("handover", a)}><UserPlus className="h-3.5 w-3.5" /> {t("cu_handOver")}</Button>}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title={t("cu_inStores")} value={s?.items_in_stores ?? 0} icon={Warehouse} color="violet" />
        <StatCard title={t("available")} value={s?.items_available ?? 0} icon={CheckCircle2} color="emerald" />
        <StatCard title={t("cu_outOfService")} value={s?.items_out_of_service ?? 0} icon={Wrench} color="amber" />
        <StatCard title={t("cu_storesCount")} value={s?.stores ?? 0} icon={Package} color="sky" />
      </div>
      <Card>
        <CardHeader>
          <Filters search={f.search} onSearch={(v) => set({ search: v })}
            action={
              <>
                {can("assets.stores.manage") && <Button variant="outline" onClick={() => setManaging(true)}><Warehouse className="h-4 w-4" /> {t("cu_stores")}</Button>}
                {can("assets.items.create") && <Button onClick={onAdd}><Plus className="h-4 w-4" /> {t("cu_addToStore")}</Button>}
              </>
            }>
            <Select className="w-48" value={f.store} onChange={(e) => set({ store: e.target.value })}>
              <option value="">{t("cu_allStores")}</option>
              {stores?.results.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </Select>
            <Select className="w-48" value={f.category} onChange={(e) => set({ category: e.target.value })}>
              <option value="">{t("cu_allCategories")}</option>
              {categories?.results.filter((c) => c.kind === "ITEM").map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
            <Select className="w-40" value={f.status} onChange={(e) => set({ status: e.target.value })}>
              <option value="">{t("allStatuses")}</option>
              <StatusOptions counts={s?.item_statuses} order={["AVAILABLE", "IN_MAINTENANCE", "RETIRED"]} selected={f.status} />
            </Select>
          </Filters>
        </CardHeader>
        <CardContent>
          <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage}
            isLoading={isLoading} onRowClick={(a) => onOpen(a.id)} emptyMessage={t("cu_noStoreItems")} />
        </CardContent>
      </Card>
      {managing && <StoresDialog onClose={() => setManaging(false)} />}
    </div>
  );
}

// ─── With employees ───────────────────────────────────────────────────────────

function WithEmployeesTab({ onAction, onOpen }: { onAction: (k: CustodyAction, a: Asset) => void; onOpen: (id: string) => void }) {
  const t = useTranslations("App");
  const { can } = useAuth();
  const locale = useLocale();
  const s = useSummary();
  const [page, setPage] = useState(1);
  const [f, setF] = useState({ search: "", category: "" });
  const set = (patch: Partial<typeof f>) => { setF({ ...f, ...patch }); setPage(1); };
  const { data: categories } = useQuery({ queryKey: ["asset-categories"], queryFn: orgService.assetCategories });
  const { data, isLoading } = useQuery({
    queryKey: ["assets", "employees", page, f],
    queryFn: () => orgService.assets({ page, page_size: PAGE_SIZE, where: "employees", search: f.search || undefined, category: f.category || undefined }),
  });

  const columns: Column<Asset>[] = [
    { key: "tag", header: t("tag"), render: (a) => <span className="font-mono text-xs font-semibold text-violet-400" dir="ltr">{a.asset_tag}</span> },
    { key: "name", header: t("asset"), render: (a) => <span className="font-medium text-white">{a.name}</span> },
    { key: "serial", header: t("serialNumber"), render: (a) => (a.serial_number ? <bdi className="font-mono text-xs text-slate-300">{a.serial_number}</bdi> : "—") },
    { key: "cat", header: t("category"), render: (a) => a.category_name },
    { key: "holder", header: t("employee"), render: (a) => a.holder ? <div><p className="text-slate-200">{a.holder.employee_name}</p><p className="text-xs text-slate-500">{a.holder.employee_code}</p></div> : "—" },
    { key: "since", header: t("cu_handOverDate"), render: (a) => formatDate(a.holder?.assigned_date) },
    { key: "by", header: t("cu_handedBy"), render: (a) => <span className="text-slate-300">{a.holder?.assigned_by_name ?? "—"}</span> },
    { key: "ack", header: t("cu_acknowledgment"), render: (a) => <SignedBadge signed={Boolean(a.holder?.signed)} /> },
    {
      key: "actions",
      header: "",
      render: (a) => (
        <div className="flex items-center justify-end gap-1" onClick={stop}>
          {a.holder && <PdfButton onDownload={() => orgService.custodyAcknowledgment(a.holder!.id, a.asset_tag, locale)} />}
          {can("assets.custody.return") && <Button size="sm" variant="outline" onClick={() => onAction("return", a)}><Undo2 className="h-3.5 w-3.5" /> {t("returnAsset")}</Button>}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title={t("cu_withEmployees")} value={s?.items_assigned ?? 0} icon={Users} color="emerald" />
        <StatCard title={t("cu_itemsTotal")} value={s?.items ?? 0} icon={Package} color="violet" />
      </div>
      <Card>
        <CardHeader>
          <Filters search={f.search} onSearch={(v) => set({ search: v })}>
            <Select className="w-52" value={f.category} onChange={(e) => set({ category: e.target.value })}>
              <option value="">{t("cu_allCategories")}</option>
              {categories?.results.filter((c) => c.kind === "ITEM").map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          </Filters>
        </CardHeader>
        <CardContent>
          <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage}
            isLoading={isLoading} onRowClick={(a) => onOpen(a.id)} emptyMessage={t("cu_noEmployeeItems")} />
        </CardContent>
      </Card>
    </div>
  );
}

// ─── Cash advances ────────────────────────────────────────────────────────────

function CashTab({ onIssue, onAction, onOpen }: { onIssue: () => void; onAction: (k: CustodyAction, a: Asset) => void; onOpen: (id: string) => void }) {
  const t = useTranslations("App");
  const { can } = useAuth();
  const locale = useLocale();
  const s = useSummary();
  const [page, setPage] = useState(1);
  const [f, setF] = useState({ search: "", status: "" });
  const set = (patch: Partial<typeof f>) => { setF({ ...f, ...patch }); setPage(1); };
  const { data, isLoading } = useQuery({
    queryKey: ["assets", "cash", page, f],
    queryFn: () => orgService.assets({ page, page_size: PAGE_SIZE, category__kind: "CASH", search: f.search || undefined, status: f.status || undefined }),
  });

  const columns: Column<Asset>[] = [
    { key: "tag", header: t("tag"), render: (a) => <span className="font-mono text-xs font-semibold text-violet-400" dir="ltr">{a.asset_tag}</span> },
    { key: "name", header: t("cu_purpose"), render: (a) => <div><p className="font-medium text-white">{a.name}</p><p className="text-xs text-slate-500">{a.category_name}</p></div> },
    { key: "emp", header: t("employee"), render: (a) => a.last ? <div><p className="text-slate-200">{a.last.employee_name}</p><p className="text-xs text-slate-500">{a.last.employee_code}</p></div> : "—" },
    { key: "amount", header: t("cu_amountHanded"), render: (a) => <span className="whitespace-nowrap">{formatCurrency(a.last?.amount ?? a.purchase_cost)}</span> },
    { key: "issued", header: t("cu_handOverDate"), render: (a) => formatDate(a.last?.assigned_date) },
    { key: "by", header: t("cu_handedBy"), render: (a) => <span className="text-slate-300">{a.last?.assigned_by_name ?? "—"}</span> },
    { key: "settled", header: t("cu_settleDate"), render: (a) => (a.last?.state === "SETTLED" ? formatDate(a.last.returned_date) : "—") },
    {
      key: "result",
      header: t("cu_result"),
      render: (a) => {
        if (a.last?.state !== "SETTLED") return <span className="text-xs text-slate-500">—</span>;
        const b = Number(a.last.balance ?? 0);
        return (
          <div className="space-y-0.5 text-xs">
            <p className={b > 0 ? "text-red-300" : b < 0 ? "text-sky-300" : "text-emerald-300"}>
              {b > 0 ? t("cu_shortageShort", { amount: formatCurrency(b) }) : b < 0 ? t("cu_owedShort", { amount: formatCurrency(-b) }) : t("cu_balanced")}
            </p>
            {a.last.shortage_resolution && <p className="text-slate-500">{t(`cu_res_${a.last.shortage_resolution}`)}</p>}
          </div>
        );
      },
    },
    { key: "status", header: t("status"), render: (a) => <CustodyStatusBadge status={a.status} /> },
    { key: "ack", header: t("cu_acknowledgment"), render: (a) => (a.last ? <SignedBadge signed={a.last.attachments.some((f) => f.kind === "SIGNED_ACK")} /> : "—") },
    {
      key: "actions",
      header: "",
      render: (a) => (
        <div className="flex items-center justify-end gap-1" onClick={stop}>
          {a.last && <PdfButton onDownload={() => orgService.custodyAcknowledgment(a.last!.id, a.asset_tag, locale)} />}
          {a.holder && can("assets.cash.settle") && <Button size="sm" onClick={() => onAction("settle", a)}><Wallet className="h-3.5 w-3.5" /> {t("cu_settle")}</Button>}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title={t("cu_cashOpen")} value={s?.cash_open ?? 0} icon={Wallet} color="sky" />
        <StatCard title={t("cu_cashOut")} value={formatCurrency(s?.cash_out ?? 0)} icon={Banknote} color="amber" />
        <StatCard title={t("cu_cashSettled")} value={s?.cash_settled ?? 0} icon={CheckCircle2} color="emerald" />
        <StatCard title={t("cu_shortagesTotal")} value={formatCurrency(s?.shortages ?? 0)} icon={AlertTriangle} color="rose" />
      </div>
      <Card>
        <CardHeader>
          <Filters search={f.search} onSearch={(v) => set({ search: v })} action={can("assets.cash.issue") && <Button onClick={onIssue}><Plus className="h-4 w-4" /> {t("cu_issueCash")}</Button>}>
            <Select className="w-44" value={f.status} onChange={(e) => set({ status: e.target.value })}>
              <option value="">{t("allStatuses")}</option>
              <StatusOptions counts={s?.cash_statuses} order={["ASSIGNED", "SETTLED"]} selected={f.status} labels={{ ASSIGNED: "cu_cashStatusOpen" }} />
            </Select>
          </Filters>
        </CardHeader>
        <CardContent>
          <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage}
            isLoading={isLoading} onRowClick={(a) => onOpen(a.id)} emptyMessage={t("cu_noCash")} />
        </CardContent>
      </Card>
    </div>
  );
}

// ─── Movements ────────────────────────────────────────────────────────────────

function MovementsTab({ onOpen }: { onOpen: (id: string) => void }) {
  const t = useTranslations("App");
  const [page, setPage] = useState(1);
  const [f, setF] = useState({ search: "", kind: "", state: "" });
  const set = (patch: Partial<typeof f>) => { setF({ ...f, ...patch }); setPage(1); };
  const { data, isLoading } = useQuery({
    queryKey: ["asset-history", "log", page, f],
    queryFn: () => orgService.assignments({
      page, page_size: PAGE_SIZE, ordering: "-assigned_date", search: f.search || undefined,
      asset__category__kind: f.kind || undefined, state: f.state || undefined,
    }),
  });

  const columns: Column<AssetAssignment>[] = [
    { key: "tag", header: t("tag"), render: (a) => <span className="font-mono text-xs font-semibold text-violet-400" dir="ltr">{a.asset_tag}</span> },
    { key: "name", header: t("asset"), render: (a) => <div><p className="text-white">{a.asset_name}</p><Badge variant={a.kind === "CASH" ? "warning" : "info"}>{t(`cu_kind_${a.kind}`)}</Badge></div> },
    { key: "emp", header: t("employee"), render: (a) => <div><p className="text-slate-200">{a.employee_name}</p><p className="text-xs text-slate-500">{a.employee_code}</p></div> },
    { key: "out", header: t("cu_handOverDate"), render: (a) => <div><p>{formatDate(a.assigned_date)}</p>{a.amount !== null && <p className="text-xs text-slate-500">{formatCurrency(a.amount)}</p>}</div> },
    { key: "by", header: t("cu_handedBy"), render: (a) => <span className="text-slate-300">{a.assigned_by_name ?? "—"}</span> },
    { key: "in", header: t("cu_closedOn"), render: (a) => (a.returned_date ? formatDate(a.returned_date) : "—") },
    { key: "state", header: t("status"), render: (a) => <Badge variant={a.state === "ACTIVE" ? "info" : "success"}>{t(`cu_state_${a.state}`)}</Badge> },
    { key: "ack", header: t("cu_acknowledgment"), render: (a) => <SignedBadge signed={a.attachments.some((f) => f.kind === "SIGNED_ACK")} /> },
    {
      key: "files",
      header: t("cu_receipts"),
      render: (a) => {
        const n = a.attachments.filter((f) => f.kind === "RECEIPT").length;
        return n ? t("cu_filesCount", { count: n }) : "—";
      },
    },
  ];

  return (
    <Card>
      <CardHeader>
        <Filters search={f.search} onSearch={(v) => set({ search: v })}>
          <Select className="w-40" value={f.kind} onChange={(e) => set({ kind: e.target.value })}>
            <option value="">{t("cu_allKinds")}</option>
            <option value="ITEM">{t("cu_kind_ITEM")}</option>
            <option value="CASH">{t("cu_kind_CASH")}</option>
          </Select>
          <Select className="w-44" value={f.state} onChange={(e) => set({ state: e.target.value })}>
            <option value="">{t("allStatuses")}</option>
            {(["ACTIVE", "RETURNED", "SETTLED"] as const).map((x) => <option key={x} value={x}>{t(`cu_state_${x}`)}</option>)}
          </Select>
        </Filters>
      </CardHeader>
      <CardContent>
        <PagedTable columns={columns} rows={data?.results ?? []} count={data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage}
          isLoading={isLoading} onRowClick={(a) => onOpen(a.asset)} emptyMessage={t("cu_noMovements")} />
      </CardContent>
    </Card>
  );
}
