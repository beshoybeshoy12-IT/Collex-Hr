/**
 * Auth hook — combines Zustand auth store with TanStack Query for profile fetching.
 */

import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "@/store";
import { authService } from "@/services/auth";
import { getAccessToken } from "@/services/api-client";
import { localizedPath } from "@/i18n/navigation";
import { restoreSavedPreferences } from "@/lib/preferences";

let appliedAt = 0;

export function useAuth() {
  const { user, isAuthenticated, isLoading, setUser, clearAuth, setLoading, hasRole, can, isHROrAbove, isManagerOrAbove } =
    useAuthStore();

  // Always refresh the stored profile once per session so permission changes apply
  const profileQuery = useQuery({
    queryKey: ["auth", "profile"],
    queryFn: authService.getProfile,
    enabled: !!getAccessToken(),
    staleTime: 5 * 60 * 1000,
    retry: false,
  });

  useEffect(() => {
    // Apply each fetched copy once. Every component calling useAuth runs this
    // effect, so re-applying would overwrite local updates (photo, name) with
    // the older cached profile.
    if (profileQuery.data && profileQuery.dataUpdatedAt > appliedAt) {
      appliedAt = profileQuery.dataUpdatedAt;
      setUser(profileQuery.data);
      restoreSavedPreferences(profileQuery.data);
    }
    if (profileQuery.error) {
      clearAuth();
    }
    // A stored profile renders right after mount while the fresh copy loads
    if (!profileQuery.isLoading || user) {
      setLoading(false);
    }
  }, [profileQuery.data, profileQuery.dataUpdatedAt, profileQuery.error, profileQuery.isLoading, user, setUser, clearAuth, setLoading]);

  return {
    user,
    isAuthenticated,
    isLoading: isLoading || (!user && profileQuery.isLoading),
    hasRole,
    can,
    isHROrAbove,
    isManagerOrAbove,
    logout: async () => {
      await authService.logout();
      clearAuth();
      if (typeof window !== "undefined") window.location.href = localizedPath("/login");
    },
  };
}
