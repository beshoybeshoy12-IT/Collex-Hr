/**
 * Auth Store — Zustand.
 * Manages authentication state and user profile globally.
 */

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { User, UserRole } from "@/types";

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;

  // Actions
  setUser: (user: User) => void;
  clearAuth: () => void;
  setLoading: (loading: boolean) => void;

  // Role checks
  hasRole: (roles: UserRole[]) => boolean;
  isHROrAbove: () => boolean;
  isManagerOrAbove: () => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      isAuthenticated: false,
      isLoading: true,

      setUser: (user) =>
        set({ user, isAuthenticated: true, isLoading: false }),

      clearAuth: () =>
        set({ user: null, isAuthenticated: false, isLoading: false }),

      setLoading: (isLoading) => set({ isLoading }),

      hasRole: (roles) => {
        const { user } = get();
        return user ? roles.includes(user.role) : false;
      },

      isHROrAbove: () => {
        const { user } = get();
        return user ? ["SUPER_ADMIN", "HR_MANAGER"].includes(user.role) : false;
      },

      isManagerOrAbove: () => {
        const { user } = get();
        return user
          ? ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER"].includes(user.role)
          : false;
      },
    }),
    {
      name: "hrms-auth",
      partialize: (state) => ({
        user: state.user,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
