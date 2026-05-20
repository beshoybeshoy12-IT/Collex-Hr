import { useTranslations } from "next-intl";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DeviceList } from "@/components/biometrics/device-list";
import { SyncPanel } from "@/components/biometrics/sync-panel";
import { Fingerprint, RefreshCw, Cpu } from "lucide-react";

export default function BiometricsPage() {
  const t = useTranslations("Biometrics");

  return (
    <div className="space-y-8 p-6">
      {/* Header */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-violet-600/20 via-indigo-600/10 to-transparent p-8 border border-white/[0.06]">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <div className="p-1.5 rounded-lg bg-violet-500/20 text-violet-400">
                <Fingerprint className="h-4 w-4" />
              </div>
              <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-violet-400">
                Hardware Integration
              </span>
            </div>
            <h1 className="text-4xl font-extrabold tracking-tight text-white mb-2">
              {t("title")}
            </h1>
            <p className="text-slate-400 max-w-xl">
              Connect and manage your biometric hardware. Synchronize attendance data with real-time logs and automated processing.
            </p>
          </div>
          
          <div className="flex items-center gap-4">
            <div className="text-right hidden md:block">
              <p className="text-xs text-slate-500 font-medium">System Integrity</p>
              <p className="text-sm font-bold text-emerald-400">Stable Connection</p>
            </div>
            <div className="h-12 w-12 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center shadow-inner">
              <Cpu className="h-6 w-6 text-violet-400" />
            </div>
          </div>
        </div>
        
        {/* Decorative elements */}
        <div className="absolute top-0 right-0 -mr-16 -mt-16 h-64 w-64 rounded-full bg-violet-600/10 blur-3xl" />
      </div>

      {/* Content Tabs */}
      <Tabs defaultValue="devices" className="w-full">
        <TabsList className="grid w-full max-w-md grid-cols-2 bg-slate-950/50 border border-white/[0.06] p-1 h-14 rounded-2xl mb-8">
          <TabsTrigger 
            value="devices" 
            className="rounded-xl data-[state=active]:bg-violet-600 data-[state=active]:text-white transition-all duration-300 gap-2"
          >
            <Cpu className="h-4 w-4" />
            {t("devices")}
          </TabsTrigger>
          <TabsTrigger 
            value="sync" 
            className="rounded-xl data-[state=active]:bg-violet-600 data-[state=active]:text-white transition-all duration-300 gap-2"
          >
            <RefreshCw className="h-4 w-4" />
            {t("sync")}
          </TabsTrigger>
        </TabsList>
        
        <TabsContent value="devices" className="focus:outline-none">
          <DeviceList />
        </TabsContent>
        
        <TabsContent value="sync" className="focus:outline-none">
          <SyncPanel />
        </TabsContent>
      </Tabs>
    </div>
  );
}
