"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
  className?: string;
}

/** Table for server-paginated DRF list endpoints (page / count). */
export function PagedTable<T extends { id: string }>({
  columns,
  rows,
  count,
  page,
  pageSize,
  onPageChange,
  isLoading,
  emptyMessage,
  onRowClick,
}: {
  columns: Column<T>[];
  rows: T[];
  count: number;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  isLoading?: boolean;
  emptyMessage?: string;
  /** makes rows clickable (e.g. open the record) */
  onRowClick?: (row: T) => void;
}) {
  const t = useTranslations("App");
  const pages = Math.max(1, Math.ceil(count / pageSize));

  return (
    <div className="space-y-4">
      <div className="overflow-x-auto rounded-xl border border-white/[0.06] bg-slate-900/50">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-white/[0.06]">
              {columns.map((c) => (
                <th key={c.key} className={cn("h-11 px-4 text-start text-xs font-semibold uppercase tracking-wider text-slate-400", c.className)}>
                  {c.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="border-b border-white/[0.03]">
                  {columns.map((c) => (
                    <td key={c.key} className="px-4 py-3">
                      <div className="h-4 animate-pulse rounded bg-white/[0.06]" />
                    </td>
                  ))}
                </tr>
              ))
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="h-24 text-center text-slate-500">
                  {emptyMessage ?? t("noData")}
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr key={row.id} onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={cn("border-b border-white/[0.03] text-slate-300 transition-colors hover:bg-white/[0.02]", onRowClick && "cursor-pointer hover:bg-white/[0.04]")}>
                  {columns.map((c) => (
                    <td key={c.key} className={cn("px-4 py-3", c.className)}>
                      {c.render(row)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between text-sm text-slate-500">
        <span>
          {count} {t("records")} · {t("page")} {page}/{pages}
        </span>
        <div className="flex gap-1">
          <Button variant="ghost" size="icon" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
            <ChevronLeft className="h-4 w-4 rtl:rotate-180" />
          </Button>
          <Button variant="ghost" size="icon" disabled={page >= pages} onClick={() => onPageChange(page + 1)}>
            <ChevronRight className="h-4 w-4 rtl:rotate-180" />
          </Button>
        </div>
      </div>
    </div>
  );
}
