import apiClient from "./api-client";
import type { Notification, PaginatedResponse } from "@/types";

export const notificationService = {
  getNotifications: async (): Promise<PaginatedResponse<Notification>> => {
    const { data } = await apiClient.get("/notifications/");
    return data;
  },

  markRead: async (id: string) => {
    const { data } = await apiClient.post(`/notifications/${id}/mark-read/`);
    return data;
  },

  markAllRead: async () => {
    const { data } = await apiClient.post("/notifications/mark-all-read/");
    return data;
  },
};
