"use client";

import { useTranslations } from "next-intl";
import { 
  Plus, 
  Settings2, 
  Trash2, 
  Wifi, 
  WifiOff, 
  RefreshCw,
  MoreVertical,
  Activity
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { 
  Card, 
  CardContent, 
  CardDescription, 
  CardHeader, 
  CardTitle 
} from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

// Mock data for initial UI
const mockDevices = [
  {
    id: "1",
    name: "Main Entrance",
    ipAddress: "192.168.1.201",
    port: 4370,
    status: "ONLINE",
    location: "Main Gate",
    lastSync: "2024-05-13 08:30 AM",
  },
  {
    id: "2",
    name: "Factory A",
    ipAddress: "192.168.1.202",
    port: 4370,
    status: "OFFLINE",
    location: "Production Floor",
    lastSync: "2024-05-12 04:00 PM",
  },
];

export function DeviceList() {
  const t = useTranslations("Biometrics");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">{t("devices")}</h2>
          <p className="text-sm text-slate-400">Manage your physical biometric hardware</p>
        </div>
        <Button className="bg-violet-600 hover:bg-violet-700">
          <Plus className="mr-2 h-4 w-4" />
          {t("addDevice")}
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {mockDevices.map((device) => (
          <Card key={device.id} className="border-white/[0.06] bg-white/[0.02] transition-all hover:bg-white/[0.04]">
            <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
              <div className="space-y-1">
                <CardTitle className="text-base font-bold text-white">{device.name}</CardTitle>
                <CardDescription className="text-xs text-slate-400">
                  {device.ipAddress}:{device.port}
                </CardDescription>
              </div>
              <Badge 
                variant="outline" 
                className={cn(
                  "border-none px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider",
                  device.status === "ONLINE" 
                    ? "bg-emerald-500/10 text-emerald-400" 
                    : "bg-slate-500/10 text-slate-400"
                )}
              >
                <div className={cn(
                  "mr-1.5 h-1.5 w-1.5 rounded-full",
                  device.status === "ONLINE" ? "bg-emerald-500 animate-pulse" : "bg-slate-500"
                )} />
                {device.status === "ONLINE" ? t("online") : t("offline")}
              </Badge>
            </CardHeader>
            <CardContent>
              <div className="mt-4 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-500">{t("location")}</span>
                  <span className="font-medium text-slate-300">{device.location}</span>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-500">{t("lastSync")}</span>
                  <span className="font-medium text-slate-300">{device.lastSync}</span>
                </div>
              </div>

              <div className="mt-6 flex gap-2">
                <Button variant="outline" size="sm" className="flex-1 border-white/10 bg-white/5 text-xs hover:bg-white/10">
                  <Settings2 className="mr-2 h-3.5 w-3.5" />
                  Edit
                </Button>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="outline" size="sm" className="w-10 border-white/10 bg-white/5 hover:bg-white/10">
                      <MoreVertical className="h-3.5 w-3.5 text-slate-400" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end" className="w-40 border-white/10 bg-slate-900 text-white">
                    <DropdownMenuItem className="cursor-pointer focus:bg-white/10">
                      <Activity className="mr-2 h-4 w-4 text-violet-400" />
                      Test Connection
                    </DropdownMenuItem>
                    <DropdownMenuItem className="cursor-pointer text-rose-400 focus:bg-rose-500/10 focus:text-rose-400">
                      <Trash2 className="mr-2 h-4 w-4" />
                      Remove
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
