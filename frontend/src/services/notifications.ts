import apiClient from "./api-client";
import type { Notification, PaginatedResponse } from "@/types";

export const notificationService = {
  getNotifications: async (): Promise<PaginatedResponse<Notification>> => {
    const { data } = await apiClient.get("/notifications/", { params: { page_size: 20 } });
    return data;
  },

  unreadCount: async (): Promise<number> => {
    const { data } = await apiClient.get("/notifications/unread-count/");
    return data.data.unread;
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
