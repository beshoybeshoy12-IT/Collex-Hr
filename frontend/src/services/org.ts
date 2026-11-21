/**
 * Organisation set-up: work locations (geofences), holidays, shifts,
 * biometric devices, employee phones, dashboard & announcements.
 */

import apiClient, { API_BASE_URL } from "./api-client";
import { downloadFile, type ExportOutput } from "./files";
import type {
  Announcement,
  ApiEnvelope,
  Asset,
  AssetAssignment,
  AssetCategory,
  AssetStore,
  CustodySummary,
  BiometricDevice,
  DashboardData,
  Holiday,
  MobileDevice,
  MobilePunch,
  PaginatedResponse,
  Shift,
  ShiftApply,
  ShiftAssignment,
  TeamToday,
  WorkLocation,
} from "@/types";

const list = async <T>(url: string, params: Record<string, unknown> = {}): Promise<PaginatedResponse<T>> =>
  (await apiClient.get(url, { params: { page_size: 100, ...params } })).data;

export type SystemSettings = {
  time_format: "24h" | "12h";
  approval_escalation_enabled: boolean;
  approval_escalation_hours: number;
  /** units whose late requests go up the tree */
  escalation_unit_ids: string[];
  /** printed on reports, forms and letters (Arabic documents use the Arabic name) */
  company_name_ar?: string;
  company_name_en?: string;
  has_logo?: boolean;
  updated_at?: string;
};

export const orgService = {
  // Company-wide display settings (time format)
  systemSettings: async (): Promise<SystemSettings> => (await apiClient.get("/settings/")).data,
  updateSystemSettings: async (patch: Partial<SystemSettings>): Promise<SystemSettings> =>
    (await apiClient.patch("/settings/", patch)).data,
  /** public: the organization's names and whether it has a logo (also before signing in) */
  branding: async (): Promise<{ company_name_ar: string; company_name_en: string; has_logo: boolean; version: number }> =>
    (await apiClient.get("/branding/")).data,
  /** public URL of the logo; `version` busts the cache when it changes */
  brandingLogoSrc: (version: number) => `${API_BASE_URL}/branding/logo/?v=${version}`,
  /** the organization's logo as a local object URL (for the preview) */
  companyLogoUrl: async (): Promise<string> => URL.createObjectURL((await apiClient.get("/settings/logo/", { responseType: "blob" })).data),
  uploadCompanyLogo: async (file: File): Promise<SystemSettings> => {
    const form = new FormData();
    form.append("logo", file);
    return (await apiClient.post("/settings/logo/", form, { headers: { "Content-Type": "multipart/form-data" } })).data;
  },
  deleteCompanyLogo: async (): Promise<SystemSettings> => (await apiClient.delete("/settings/logo/")).data,

  // Dashboard
  dashboard: async (): Promise<DashboardData> =>
    (await apiClient.get<ApiEnvelope<DashboardData>>("/reports/dashboard/")).data.data,
  teamToday: async (): Promise<TeamToday> =>
    (await apiClient.get<ApiEnvelope<TeamToday>>("/attendance/team-today/")).data.data,
  /** Attendance report for any period (YYYY-MM-DD) as CSV, Excel or PDF. */
  attendanceReport: (from: string, to: string, output: ExportOutput, lang: string) =>
    downloadFile("/reports/attendance/monthly/", { from_date: from, to_date: to, export: output, lang },
      `attendance_${from}_${to}.${output}`),

  // Work locations
  locations: () => list<WorkLocation>("/attendance/locations/"),
  saveLocation: async (loc: Partial<WorkLocation>) =>
    loc.id
      ? (await apiClient.patch(`/attendance/locations/${loc.id}/`, loc)).data
      : (await apiClient.post("/attendance/locations/", loc)).data,
  deleteLocation: async (id: string) => apiClient.delete(`/attendance/locations/${id}/`),

  // Holidays
  holidays: (year?: number) => list<Holiday>("/attendance/holidays/", year ? { year } : {}),
  saveHoliday: async (h: Partial<Holiday>) =>
    h.id ? (await apiClient.patch(`/attendance/holidays/${h.id}/`, h)).data : (await apiClient.post("/attendance/holidays/", h)).data,
  deleteHoliday: async (id: string) => apiClient.delete(`/attendance/holidays/${id}/`),

  // Shifts
  shifts: () => list<Shift>("/attendance/shifts/"),
  saveShift: async (s: Partial<Shift> & ShiftApply) =>
    s.id ? (await apiClient.patch(`/attendance/shifts/${s.id}/`, s)).data : (await apiClient.post("/attendance/shifts/", s)).data,

  // Shift schedule (per-date overrides of the employee's default shift)
  shiftAssignments: async (params: Record<string, unknown> = {}): Promise<PaginatedResponse<ShiftAssignment>> =>
    (await apiClient.get("/attendance/shift-assignments/", { params })).data,
  assignShift: async (payload: {
    employees: string[];
    departments: string[];
    shift: string;
    start_date: string;
    end_date: string | null;
    note: string;
  }) => (await apiClient.post("/attendance/shift-assignments/bulk/", payload)).data,
  deleteShiftAssignment: async (id: string) => apiClient.delete(`/attendance/shift-assignments/${id}/`),

  /** a Google Maps link (short ones too) or "lat, lng" → the point */
  locationFromMapLink: async (url: string): Promise<{ latitude: string; longitude: string; url: string }> =>
    (await apiClient.post("/attendance/locations/map-link/", { url })).data.data,

  // Employee phones (device binding)
  devices: (params: Record<string, unknown> = {}) => list<MobileDevice>("/auth/devices/", params),
  approveDevice: async (id: string) => (await apiClient.post(`/auth/devices/${id}/approve/`)).data,
  blockDevice: async (id: string) => (await apiClient.post(`/auth/devices/${id}/block/`)).data,
  /** approve this phone in place of the employee's current one (blocked) */
  replaceDevice: async (id: string) => (await apiClient.post(`/auth/devices/${id}/replace/`)).data,
  mobilePunches: (params: Record<string, unknown> = {}) => list<MobilePunch>("/attendance/mobile-punches/", params),

  // Biometric devices
  biometricDevices: () => list<BiometricDevice>("/attendance/devices/"),
  saveBiometricDevice: async (d: Partial<BiometricDevice> & { password?: number }) =>
    d.id ? (await apiClient.patch(`/attendance/devices/${d.id}/`, d)).data : (await apiClient.post("/attendance/devices/", d)).data,
  deleteBiometricDevice: async (id: string) => apiClient.delete(`/attendance/devices/${id}/`),
  syncDevice: async (id: string) => (await apiClient.post(`/attendance/devices/${id}/sync/`)).data,
  syncAll: async () => (await apiClient.post("/attendance/devices/sync-all/")).data,

  // Announcements
  announcements: () => list<Announcement>("/notifications/announcements/"),
  createAnnouncement: async (a: Partial<Announcement>) => (await apiClient.post("/notifications/announcements/", a)).data,
  deleteAnnouncement: async (id: string) => apiClient.delete(`/notifications/announcements/${id}/`),

  // Assets
  assets: (params: Record<string, unknown> = {}) => list<Asset>("/assets/", params),
  assetSummary: async (): Promise<CustodySummary> => (await apiClient.get("/assets/summary/")).data,
  assetStores: () => list<AssetStore>("/assets/stores/", { page_size: 100 }),
  saveAssetStore: async ({ id, ...s }: Partial<AssetStore>): Promise<AssetStore> =>
    id ? (await apiClient.patch(`/assets/stores/${id}/`, s)).data : (await apiClient.post("/assets/stores/", s)).data,
  deleteAssetStore: async (id: string) => apiClient.delete(`/assets/stores/${id}/`),
  /** an item in the stores: move it to another store and/or set it available / in maintenance / retired */
  stockAsset: async (id: string, body: { store?: string; status?: string }): Promise<Asset> =>
    (await apiClient.post(`/assets/${id}/stock/`, body)).data,
  asset: async (id: string): Promise<Asset> => (await apiClient.get(`/assets/${id}/`)).data,
  /** cash custody: created and handed to the employee in one step (issued once, closed by its settlement) */
  issueCash: async (body: { category: string; name: string; employee: string; assigned_date: string; amount: string; specs?: Record<string, string>; description?: string; notes?: string }): Promise<Asset> =>
    (await apiClient.post("/assets/issue-cash/", body)).data,
  assetCategories: () => list<AssetCategory>("/assets/categories/", { page_size: 100 }),
  saveAssetCategory: async ({ id, ...c }: Partial<AssetCategory>): Promise<AssetCategory> =>
    id ? (await apiClient.patch(`/assets/categories/${id}/`, c)).data : (await apiClient.post("/assets/categories/", c)).data,
  deleteAssetCategory: async (id: string) => apiClient.delete(`/assets/categories/${id}/`),
  saveAsset: async ({ id, ...a }: Partial<Asset>) =>
    id ? (await apiClient.patch(`/assets/${id}/`, a)).data : (await apiClient.post("/assets/", a)).data,
  deleteAsset: async (id: string) => apiClient.delete(`/assets/${id}/`),
  assignments: (params: Record<string, unknown> = {}) => list<AssetAssignment>("/assets/assignments/", params),
  /** hand a custody over to an employee */
  assignAsset: async (body: { asset: string; employee: string; assigned_date: string; amount?: string; handover_condition?: string; notes?: string }) =>
    (await apiClient.post("/assets/assignments/", body)).data,
  /** an item comes back */
  returnAsset: async (assignmentId: string, body: { returned_date: string; condition?: string; store?: string; notes?: string }) =>
    (await apiClient.post(`/assets/assignments/${assignmentId}/return/`, body)).data,
  /** cash is closed: spent + handed back, how a shortage is closed, and the receipts */
  settleAsset: async (
    assignmentId: string,
    body: { settled_date: string; spent_amount: string; returned_amount: string; shortage_resolution?: string; shortage_reason?: string; deduction_installments?: number },
    files: File[]
  ) => {
    const form = new FormData();
    Object.entries(body).forEach(([k, v]) => v !== undefined && v !== "" && form.append(k, String(v)));
    files.forEach((f) => form.append("files", f));
    return (await apiClient.post(`/assets/assignments/${assignmentId}/settle/`, form, { headers: { "Content-Type": "multipart/form-data" } })).data;
  },
  /** the custody receipt acknowledgment the employee signs (PDF) */
  custodyAcknowledgment: (assignmentId: string, tag: string, lang: string) =>
    downloadFile(`/assets/assignments/${assignmentId}/acknowledgment/`, { lang }, `${tag}_acknowledgment.pdf`),
  /** keep the acknowledgment signed by the employee (a new upload replaces the previous one) */
  uploadSignedAcknowledgment: async (assignmentId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return (await apiClient.post(`/assets/assignments/${assignmentId}/signed-acknowledgment/`, form, { headers: { "Content-Type": "multipart/form-data" } })).data;
  },
  /** a receipt kept with a handover */
  downloadAssetFile: (assignmentId: string, fileId: string, name: string) =>
    downloadFile(`/assets/assignments/${assignmentId}/files/${fileId}/`, {}, name),
  /** a receipt as a local object URL, to preview (images) or open in a new tab (PDF) */
  assetFileUrl: async (assignmentId: string, fileId: string): Promise<string> => {
    const { data } = await apiClient.get(`/assets/assignments/${assignmentId}/files/${fileId}/`, { responseType: "blob" });
    return URL.createObjectURL(data);
  },
};
