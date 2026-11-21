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

  // Access checks
  hasRole: (roles: UserRole[]) => boolean;
  /** True if the user holds any of the permission codes (Super Admins hold all). */
  can: (...codes: string[]) => boolean;
  /** Access level: Super Admin or back office. */
  isHROrAbove: () => boolean;
  /** Oversees other employees: team managers or back office. */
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

      can: (...codes) => {
        const { user } = get();
        if (!user) return false;
        if (user.role === "SUPER_ADMIN") return true;
        const perms = user.permissions ?? [];
        return codes.some((c) => perms.includes(c));
      },

      isHROrAbove: () => {
        const { user } = get();
        return user ? ["SUPER_ADMIN", "HR_MANAGER"].includes(user.role) : false;
      },

      isManagerOrAbove: () => {
        const { user, can } = get();
        return user ? ["SUPER_ADMIN", "HR_MANAGER"].includes(user.role) || can("team.members.view") : false;
      },
    }),
    {
      name: "hrms-auth",
      // Rehydrated after mount (Providers) so the first render matches the server HTML
      skipHydration: true,
      partialize: (state) => ({
        user: state.user,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
