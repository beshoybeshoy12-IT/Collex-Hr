/**
 * Auth hook — combines Zustand auth store with TanStack Query for profile fetching.
 */

import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "@/store";
import { authService } from "@/services/auth";
import { getAccessToken } from "@/services/api-client";

export function useAuth() {
  const { user, isAuthenticated, isLoading, setUser, clearAuth, setLoading, hasRole, isHROrAbove, isManagerOrAbove } =
    useAuthStore();

  const profileQuery = useQuery({
    queryKey: ["auth", "profile"],
    queryFn: authService.getProfile,
    enabled: !!getAccessToken() && !user,
    retry: false,
  });

  useEffect(() => {
    if (profileQuery.data) {
      setUser(profileQuery.data);
    }
    if (profileQuery.error) {
      clearAuth();
    }
    if (!profileQuery.isLoading) {
      setLoading(false);
    }
  }, [profileQuery.data, profileQuery.error, profileQuery.isLoading, setUser, clearAuth, setLoading]);

  return {
    user,
    isAuthenticated,
    isLoading: isLoading || profileQuery.isLoading,
    hasRole,
    isHROrAbove,
    isManagerOrAbove,
    logout: () => {
      authService.logout();
      clearAuth();
    },
  };
}
