"use client";

import { useTranslations } from "next-intl";
import { Cpu, Fingerprint, RefreshCw } from "lucide-react";
import { RoleGuard } from "@/components/auth/role-guard";
import { EditGate } from "@/components/auth/edit-gate";
import { PageHeader } from "@/components/common/page";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DeviceList } from "@/components/biometrics/device-list";
import { SyncPanel } from "@/components/biometrics/sync-panel";

export default function BiometricsPage() {
  const t = useTranslations("Biometrics");
  const tApp = useTranslations("App");

  return (
    <RoleGuard permissions={["biometrics.devices.view"]}>
      <div className="space-y-8">
        <PageHeader title={t("title")} subtitle={tApp("biometricSubtitle")} icon={Fingerprint} />
        <Tabs defaultValue="devices">
          <TabsList className="mb-6 bg-slate-900/60">
            <TabsTrigger value="devices" className="gap-2"><Cpu className="h-4 w-4" /> {t("devices")}</TabsTrigger>
            <TabsTrigger value="sync" className="gap-2"><RefreshCw className="h-4 w-4" /> {t("sync")}</TabsTrigger>
          </TabsList>
          <TabsContent value="devices"><EditGate edit="biometrics.devices.manage"><DeviceList /></EditGate></TabsContent>
          <TabsContent value="sync"><EditGate edit="biometrics.devices.manage"><SyncPanel /></EditGate></TabsContent>
        </Tabs>
      </div>
    </RoleGuard>
  );
}
