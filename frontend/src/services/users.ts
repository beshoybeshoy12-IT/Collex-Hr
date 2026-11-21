/** User accounts and permission roles (Users & permissions page). */

import apiClient from "./api-client";
import type { AccessRole, PaginatedResponse, PermissionCatalog, User, UserRole } from "@/types";

export interface UserFilters {
  page?: number;
  page_size?: number;
  search?: string;
  role?: string;
  is_active?: string;
  access_role?: string;
  ordering?: string;
  /** web = HR back office, app = mobile-app staff */
  audience?: "web" | "app";
}

export interface UserPayload {
  id?: string;
  email?: string;
  first_name?: string;
  last_name?: string;
  role?: UserRole;
  access_role?: string | null;
  is_active?: boolean;
  must_change_password?: boolean;
  preferred_language?: "ar" | "en";
  password?: string;
  web_enabled?: boolean;
  app_enabled?: boolean;
  /** may keep more than one approved phone */
  multi_device?: boolean;
}

export const usersService = {
  list: async (filters: UserFilters = {}): Promise<PaginatedResponse<User>> =>
    (await apiClient.get("/auth/users/", { params: filters })).data,
  get: async (id: string): Promise<User> => (await apiClient.get(`/auth/users/${id}/`)).data,
  /** Accounts are created with the employee file; this only changes an existing one. */
  save: async ({ id, ...body }: UserPayload & { id: string }): Promise<User> => (await apiClient.patch(`/auth/users/${id}/`, body)).data,
  /**
   * The code that binds the employee's phone. none: the open one (null while a phone is bound);
   * "renew": a new code; "change_phone": block the bound phone now and give a new code.
   */
  deviceCode: async (id: string, action?: "renew" | "change_phone"): Promise<{ code: string | null; created_at: string | null; bound_device: { model: string; approved_at: string | null } | null }> =>
    (await apiClient.post(`/auth/users/${id}/device-code/`, action ? { [action]: true } : {})).data.data,

  /** like Active Directory: `mustChange` = change it at the next sign-in */
  resetPassword: async (id: string, password: string, mustChange = true) =>
    (await apiClient.post(`/auth/users/${id}/reset-password/`, { password, must_change: mustChange })).data,

  roles: async (): Promise<PaginatedResponse<AccessRole>> =>
    (await apiClient.get("/auth/roles/", { params: { page_size: 100 } })).data,
  catalog: async (): Promise<PermissionCatalog> => (await apiClient.get("/auth/roles/catalog/")).data.data,
  saveRole: async ({ id, ...body }: Partial<AccessRole>): Promise<AccessRole> =>
    id ? (await apiClient.patch(`/auth/roles/${id}/`, body)).data : (await apiClient.post("/auth/roles/", body)).data,
  deleteRole: async (id: string) => apiClient.delete(`/auth/roles/${id}/`),
  /** confirm the role is still right (periodic access review) */
  reviewRole: async (id: string): Promise<AccessRole> => (await apiClient.post(`/auth/roles/${id}/review/`)).data,
};
