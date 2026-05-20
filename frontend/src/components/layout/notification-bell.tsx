"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { notificationService } from "@/services/notifications";
import { 
  Bell, 
  CheckCheck, 
  Circle,
  ExternalLink,
  Inbox
} from "lucide-react";
import { 
  DropdownMenu, 
  DropdownMenuContent, 
  DropdownMenuItem, 
  DropdownMenuTrigger,
  DropdownMenuSeparator
} from "@/components/ui/dropdown-menu";
import { Badge } from "@/components/ui/badge";
import Link from "next/link";
import { formatDistanceToNow } from "date-fns";
import { useTranslations } from "next-intl";

export function NotificationBell() {
  const t = useTranslations("Notifications");
  const queryClient = useQueryClient();
  
  // Poll for notifications every 30 seconds
  const { data } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => notificationService.getNotifications(),
    refetchInterval: 30000, 
  });

  const notifications = data?.results || [];
  const unreadCount = notifications.filter(n => !n.is_read).length;

  const markReadMutation = useMutation({
    mutationFn: (id: string) => notificationService.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllReadMutation = useMutation({
    mutationFn: () => notificationService.markAllRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="relative rounded-full p-2 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white">
          <Bell className="h-5 w-5" />
          {unreadCount > 0 && (
            <span className="absolute right-1.5 top-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-red-500 text-[10px] font-bold text-white ring-2 ring-slate-900">
              {unreadCount > 9 ? "9+" : unreadCount}
            </span>
          )}
        </button>
      </DropdownMenuTrigger>
      
      <DropdownMenuContent align="end" className="w-80 border-slate-800 bg-slate-900 p-0 text-slate-300">
        <div className="flex items-center justify-between p-4">
          <h4 className="font-semibold text-white">{t("title")}</h4>
          {unreadCount > 0 && (
            <button 
              onClick={() => markAllReadMutation.mutate()}
              className="text-xs text-violet-400 hover:text-violet-300"
            >
              {t("markAllRead")}
            </button>
          )}
        </div>
        
        <DropdownMenuSeparator className="bg-slate-800" />
        
        <div className="max-h-[400px] overflow-y-auto">
          {notifications.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-slate-500">
              <Inbox className="mb-2 h-8 w-8 opacity-20" />
              <p className="text-xs">{t("noNotifications")}</p>
            </div>
          ) : (
            notifications.map((n) => (
              <DropdownMenuItem 
                key={n.id} 
                className={`flex flex-col items-start gap-1 border-b border-slate-800/50 p-4 last:border-0 focus:bg-slate-800/50 ${!n.is_read ? 'bg-violet-500/5' : ''}`}
                onClick={() => !n.is_read && markReadMutation.mutate(n.id)}
              >
                <div className="flex w-full items-start justify-between gap-2">
                  <span className={`text-sm font-medium ${!n.is_read ? 'text-white' : 'text-slate-300'}`}>
                    {n.title}
                  </span>
                  {!n.is_read && <Circle className="mt-1 h-2 w-2 fill-violet-500 text-violet-500" />}
                </div>
                <p className="text-xs text-slate-400 line-clamp-2">
                  {n.message}
                </p>
                <div className="mt-2 flex w-full items-center justify-between text-[10px] text-slate-500">
                  <span>{formatDistanceToNow(new Date(n.created_at), { addSuffix: true })}</span>
                  {n.link && (
                    <Link href={n.link} className="flex items-center gap-1 text-violet-400 hover:underline">
                      {t("view")} <ExternalLink className="h-2 w-2" />
                    </Link>
                  )}
                </div>
              </DropdownMenuItem>
            ))
          )}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
