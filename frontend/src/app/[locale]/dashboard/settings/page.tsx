"use client";

import { RoleGuard } from "@/components/auth/role-guard";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Settings, Shield, Bell, Database } from "lucide-react";

export default function SettingsPage() {
  return (
    <RoleGuard allowedRoles={["SUPER_ADMIN"]}>
      <div className="space-y-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Settings</h1>
          <p className="mt-1 text-sm text-slate-400">System configuration — SuperAdmin only</p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-violet-500/15 p-2"><Settings className="h-5 w-5 text-violet-400" /></div>
                <div><CardTitle>General Settings</CardTitle><CardDescription>Company & platform configuration</CardDescription></div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Company Name</label>
                <Input defaultValue="HR Collex" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Work Start Time</label>
                <Input defaultValue="09:00" type="time" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Late Threshold (minutes)</label>
                <Input defaultValue="15" type="number" />
              </div>
              <Button className="mt-2">Save Changes</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-emerald-500/15 p-2"><Shield className="h-5 w-5 text-emerald-400" /></div>
                <div><CardTitle>Security</CardTitle><CardDescription>Authentication & access control</CardDescription></div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">JWT Access Token Lifetime (min)</label>
                <Input defaultValue="30" type="number" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Min Password Length</label>
                <Input defaultValue="10" type="number" />
              </div>
              <Button className="mt-2">Save Changes</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-sky-500/15 p-2"><Database className="h-5 w-5 text-sky-400" /></div>
                <div><CardTitle>Biometric Devices</CardTitle><CardDescription>Configure attendance hardware</CardDescription></div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Device IP Address</label>
                <Input defaultValue="192.168.1.100" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">Sync Interval (minutes)</label>
                <Input defaultValue="5" type="number" />
              </div>
              <Button className="mt-2">Test Connection</Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-amber-500/15 p-2"><Bell className="h-5 w-5 text-amber-400" /></div>
                <div><CardTitle>Notifications</CardTitle><CardDescription>Email & alert preferences</CardDescription></div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">SMTP Host</label>
                <Input defaultValue="smtp.gmail.com" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-slate-300">From Email</label>
                <Input defaultValue="noreply@hrms.com" type="email" />
              </div>
              <Button className="mt-2">Save Changes</Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleGuard>
  );
}
