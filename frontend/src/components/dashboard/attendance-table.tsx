"use client";

import React, { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  useReactTable,
  getCoreRowModel,
  flexRender,
  ColumnDef,
  getPaginationRowModel,
} from "@tanstack/react-table";
import { Download, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { useFilterStore } from "@/store/filter-store";
import { attendanceService } from "@/services/attendance";
import type { AttendanceRecord } from "@/types";
import { useTranslations } from "next-intl";

export function AttendanceTable() {
  const t = useTranslations("Dashboard");
  const tCommon = useTranslations("Common");
  const tAttendance = useTranslations("Attendance");
  const { department, date, employeeName, setEmployeeName } = useFilterStore();
  const [pageIndex, setPageIndex] = React.useState(0);
  const pageSize = 10;

  // React Query Hook
  const { data, isLoading, isError } = useQuery({
    queryKey: ["attendance", { pageIndex, pageSize, department, date, employeeName }],
    queryFn: () =>
      attendanceService.getRecords({
        page: pageIndex + 1,
        page_size: pageSize,
        department: department || undefined,
        date: date || undefined,
        search: employeeName || undefined,
      }),
  });

  const records = data?.results || [];
  const totalCount = data?.count || 0;

  // Table Columns
  const columns = useMemo<ColumnDef<AttendanceRecord>[]>(
    () => [
      {
        accessorKey: "employee_name",
        header: tAttendance("employeeName"),
        cell: (info) => <div className="font-medium text-white">{String(info.getValue())}</div>,
      },
      {
        accessorKey: "date",
        header: tCommon("date"),
      },
      {
        accessorKey: "first_check_in",
        header: tAttendance("checkIn"),
        cell: (info) => info.getValue() ? new Date(info.getValue() as string).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) : '-',
      },
      {
        accessorKey: "last_check_out",
        header: tAttendance("checkOut"),
        cell: (info) => info.getValue() ? new Date(info.getValue() as string).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) : '-',
      },
      {
        accessorKey: "status",
        header: tCommon("status"),
        cell: (info) => {
          const status = info.getValue() as string;
          let variant: "success" | "danger" | "warning" | "neutral" | "info" = "neutral";
          let translatedStatus = status;
          if (status === "PRESENT") { variant = "success"; translatedStatus = tCommon("present"); }
          else if (status === "LATE") { variant = "warning"; translatedStatus = tCommon("late"); }
          else if (status === "ABSENT") { variant = "danger"; translatedStatus = tCommon("absent"); }
          else if (status === "ON_LEAVE") { variant = "info"; translatedStatus = tCommon("onLeave"); }

          return <Badge variant={variant}>{translatedStatus}</Badge>;
        },
      },
      {
        accessorKey: "total_work_hours",
        header: tAttendance("workHours"),
        cell: (info) => `${info.getValue() || 0}h`,
      },
    ],
    [tAttendance, tCommon]
  );

  const table = useReactTable({
    data: records,
    columns,
    pageCount: Math.ceil(totalCount / pageSize),
    state: {
      pagination: {
        pageIndex,
        pageSize,
      },
    },
    onPaginationChange: (updater) => {
      if (typeof updater === 'function') {
        setPageIndex(updater({ pageIndex, pageSize }).pageIndex);
      } else {
        setPageIndex(updater.pageIndex);
      }
    },
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    manualPagination: true,
  });

  const exportToCSV = () => {
    // Basic CSV export logic
    const headers = columns.map((c) => c.header).join(",");
    const rows = records.map((r) => 
      `${r.employee_name},${r.date},${r.first_check_in},${r.last_check_out},${r.status},${r.total_work_hours}`
    ).join("\n");
    const csvContent = "data:text/csv;charset=utf-8," + headers + "\n" + rows;
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", "attendance_report.csv");
    document.body.appendChild(link);
    link.click();
  };

  return (
    <div className="rounded-2xl border border-white/[0.06] bg-slate-900/50 p-6 backdrop-blur-xl">
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4 mb-6">
        <h3 className="text-lg font-semibold text-white">{t("dailyAttendance")}</h3>
        <div className="flex items-center gap-3 w-full sm:w-auto">
          {/* Search input managed by Zustand */}
          <div className="relative flex-1 sm:w-64">
            <Search className="absolute start-2.5 top-2.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              placeholder={tCommon("search")}
              className="w-full rounded-lg border border-slate-700 bg-slate-800/50 py-2 ps-9 pe-4 text-sm text-white focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500"
              value={employeeName}
              onChange={(e) => setEmployeeName(e.target.value)}
            />
          </div>
          <button 
            onClick={exportToCSV}
            className="flex items-center gap-2 rounded-lg bg-slate-800 px-4 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-700"
          >
            <Download className="h-4 w-4" />
            {t("export")}
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-sm text-slate-400">
          <thead className="border-b border-slate-800 bg-slate-800/50 text-slate-300">
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <th key={header.id} className="px-4 py-3 font-medium">
                    {flexRender(header.column.columnDef.header, header.getContext())}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody className="divide-y divide-slate-800/50">
            {isLoading ? (
              // Loading Skeleton
              Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="animate-pulse">
                  <td className="px-4 py-4"><div className="h-4 w-32 rounded bg-slate-800"></div></td>
                  <td className="px-4 py-4"><div className="h-4 w-24 rounded bg-slate-800"></div></td>
                  <td className="px-4 py-4"><div className="h-4 w-16 rounded bg-slate-800"></div></td>
                  <td className="px-4 py-4"><div className="h-4 w-16 rounded bg-slate-800"></div></td>
                  <td className="px-4 py-4"><div className="h-6 w-20 rounded-full bg-slate-800"></div></td>
                  <td className="px-4 py-4"><div className="h-4 w-12 rounded bg-slate-800"></div></td>
                </tr>
              ))
            ) : isError ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-red-400">
                  Failed to load attendance data.
                </td>
              </tr>
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No records found.
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-slate-800/30">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-4 py-3">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Controls */}
      <div className="mt-4 flex items-center justify-between text-sm text-slate-400">
        <div>
          Showing {pageIndex * pageSize + 1} to {Math.min((pageIndex + 1) * pageSize, totalCount)} of {totalCount} entries
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => table.previousPage()}
            disabled={!table.getCanPreviousPage()}
            className="rounded-md border border-slate-700 bg-slate-800 px-3 py-1 hover:bg-slate-700 disabled:opacity-50"
          >
            Previous
          </button>
          <button
            onClick={() => table.nextPage()}
            disabled={!table.getCanNextPage()}
            className="rounded-md border border-slate-700 bg-slate-800 px-3 py-1 hover:bg-slate-700 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
