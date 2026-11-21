/**
 * Auth API service — login, logout, profile, password reset.
 */

import apiClient, { setTokens, clearTokens } from "./api-client";
import type { AuthTokens, LoginCredentials, User } from "@/types";

export const authService = {
  login: async (credentials: LoginCredentials): Promise<AuthTokens> => {
    // client "web": the API refuses employee-level accounts here (they use the mobile app)
    const { data } = await apiClient.post<AuthTokens>("/auth/login/", { ...credentials, client: "web" });
    setTokens(data.access, data.refresh);
    return data;
  },

  /** Blacklists the refresh token on the server, then clears local tokens. */
  logout: async () => {
    const refresh = typeof window !== "undefined" ? localStorage.getItem("refresh_token") : null;
    try {
      if (refresh) await apiClient.post("/auth/logout/", { refresh });
    } catch {
      // token may already be expired — logging out locally is enough
    } finally {
      clearTokens();
    }
  },

  getProfile: async (): Promise<User> => {
    const { data } = await apiClient.get<User>("/auth/profile/");
    return data;
  },

  changePassword: async (oldPassword: string, newPassword: string) => {
    const { data } = await apiClient.post("/auth/change-password/", {
      old_password: oldPassword,
      new_password: newPassword,
    });
    if (data?.data?.access) setTokens(data.data.access, data.data.refresh);
    return data;
  },

  /** Ask for an account (waits for HR). */
  signup: async (body: { first_name: string; last_name: string; phone_number: string; email?: string; national_id?: string; job_note?: string; password: string; confirm_password: string }) =>
    (await apiClient.post("/auth/signup/", { ...body, client: "web" })).data,

  forgotPassword: async (email: string) => {
    const { data } = await apiClient.post("/auth/forgot-password/", { email });
    return data;
  },

  resetPassword: async (email: string, code: string, newPassword: string) => {
    const { data } = await apiClient.post("/auth/reset-password/", {
      email,
      code,
      new_password: newPassword,
    });
    return data;
  },
};
