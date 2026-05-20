"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { 
  RefreshCw, 
  Download, 
  History, 
  CheckCircle2, 
  AlertCircle,
  Clock,
  UserCheck
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { 
  Card, 
  CardContent, 
  CardDescription, 
  CardHeader, 
  CardTitle 
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

// Mock recent logs
const recentLogs = [
  { id: 1, employee: "Ahmed Ali", time: "08:00 AM", type: "CHECK_IN", device: "Main Entrance" },
  { id: 2, employee: "Sarah Hassan", time: "08:15 AM", type: "CHECK_IN", device: "Main Entrance" },
  { id: 3, employee: "John Doe", time: "08:22 AM", type: "CHECK_IN", device: "Factory A" },
  { id: 4, employee: "Fatma Nour", time: "08:30 AM", type: "CHECK_IN", device: "Main Entrance" },
];

export function SyncPanel() {
  const t = useTranslations("Biometrics");
  const [syncing, setSyncing] = useState(false);
  const [progress, setProgress] = useState(0);

  const handleSync = () => {
    setSyncing(true);
    setProgress(10);
    
    // Simulate progress
    const interval = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 100) {
          clearInterval(interval);
          setTimeout(() => {
            setSyncing(false);
            setProgress(0);
          }, 1000);
          return 100;
        }
        return prev + 15;
      });
    }, 400);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-6">
        <Card className="border-white/[0.06] bg-white/[0.02] shadow-2xl">
          <CardHeader>
            <CardTitle className="text-xl font-bold text-white flex items-center gap-2">
              <Download className="h-5 w-5 text-violet-400" />
              {t("pullAttendance")}
            </CardTitle>
            <CardDescription className="text-slate-400">
              {t("pullDesc")}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="p-6 rounded-2xl bg-slate-900/50 border border-white/[0.06] flex flex-col items-center justify-center text-center">
              {syncing ? (
                <div className="w-full space-y-4">
                  <div className="flex items-center justify-center">
                    <RefreshCw className="h-10 w-10 text-violet-500 animate-spin" />
                  </div>
                  <div className="space-y-2">
                    <p className="text-sm font-medium text-white">{t("syncing")}</p>
                    <Progress value={progress} className="h-2 bg-white/5" />
                    <p className="text-[10px] text-slate-500 uppercase tracking-widest">{progress}% Complete</p>
                  </div>
                </div>
              ) : (
                <>
                  <div className="h-16 w-16 rounded-full bg-violet-500/10 flex items-center justify-center mb-4">
                    <RefreshCw className="h-8 w-8 text-violet-400" />
                  </div>
                  <h3 className="text-lg font-bold text-white mb-2">Ready to Synchronize</h3>
                  <p className="text-sm text-slate-400 mb-6 max-w-sm">
                    Connecting to all active biometric devices to fetch the latest attendance logs for today.
                  </p>
                  <Button 
                    onClick={handleSync}
                    className="bg-violet-600 hover:bg-violet-700 h-12 px-8 rounded-xl shadow-lg shadow-violet-500/20"
                  >
                    <Download className="mr-2 h-4 w-4" />
                    {t("syncNow")}
                  </Button>
                </>
              )}
            </div>

            <div className="grid grid-cols-3 gap-4">
              <div className="p-4 rounded-xl bg-white/[0.02] border border-white/[0.06]">
                <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Devices</p>
                <p className="text-xl font-bold text-white">2 <span className="text-[10px] font-normal text-emerald-400 ml-1">Active</span></p>
              </div>
              <div className="p-4 rounded-xl bg-white/[0.02] border border-white/[0.06]">
                <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Last Sync</p>
                <p className="text-xs font-bold text-white">12 minutes ago</p>
              </div>
              <div className="p-4 rounded-xl bg-white/[0.02] border border-white/[0.06]">
                <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Errors</p>
                <p className="text-xl font-bold text-emerald-500">0</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-white/[0.06] bg-white/[0.02]">
          <CardHeader>
            <CardTitle className="text-base font-bold text-white flex items-center gap-2">
              <History className="h-4 w-4 text-slate-400" />
              {t("recentLogs")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {recentLogs.map((log) => (
                <div key={log.id} className="flex items-center justify-between p-3 rounded-xl hover:bg-white/[0.02] transition-colors border border-transparent hover:border-white/[0.06]">
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-full bg-slate-800 flex items-center justify-center">
                      <UserCheck className="h-4 w-4 text-violet-400" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-white">{log.employee}</p>
                      <p className="text-[10px] text-slate-500">{log.device}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-white">{log.time}</p>
                    <Badge variant="outline" className="text-[10px] border-emerald-500/20 bg-emerald-500/5 text-emerald-400">
                      {log.type}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-6">
        <Card className="border-white/[0.06] bg-violet-600/10 border-violet-500/20">
          <CardHeader>
            <CardTitle className="text-base font-bold text-white">System Status</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span className="text-sm text-slate-300">Biometric Service Active</span>
            </div>
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span className="text-sm text-slate-300">Redis Connection OK</span>
            </div>
            <div className="flex items-center gap-3 text-slate-500">
              <Clock className="h-4 w-4" />
              <span className="text-sm">Auto-sync: Every 15 mins</span>
            </div>
          </CardContent>
        </Card>

        <Card className="border-white/[0.06] bg-white/[0.02]">
          <CardHeader>
            <CardTitle className="text-base font-bold text-white">Sync Troubleshooting</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-xs text-slate-400 leading-relaxed">
              If a device is marked as offline, ensure it has a static IP address and that port 4370 is open on your firewall.
            </p>
            <Button variant="link" className="text-violet-400 p-0 h-auto text-xs">
              View Hardware Guide →
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
