/**
 * Auth API service — login, logout, profile, token refresh.
 */

import apiClient, { setTokens, clearTokens } from "./api-client";
import type { AuthTokens, LoginCredentials, User } from "@/types";

export const authService = {
  login: async (credentials: LoginCredentials): Promise<AuthTokens> => {
    const { data } = await apiClient.post<AuthTokens>("/auth/login/", credentials);
    setTokens(data.access, data.refresh);
    return data;
  },

  logout: () => {
    clearTokens();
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
    return data;
  },
};
