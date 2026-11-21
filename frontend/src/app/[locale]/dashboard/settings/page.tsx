"use client";

import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Camera, KeyRound, Settings, Trash2, UserCog } from "lucide-react";
import { PageHeader } from "@/components/common/page";
import { UserAvatar } from "@/components/common/user-avatar";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, FormError, Select } from "@/components/ui/form";
import { authService } from "@/services/auth";
import apiClient from "@/services/api-client";
import { useAuth } from "@/hooks/use-auth";
import { useAuthStore } from "@/store";
import { apiErrorMessage } from "@/lib/api-error";
import type { User } from "@/types";
import { useSwitchLocale } from "@/components/layout/language-switcher";

export default function SettingsPage() {
  const t = useTranslations("App");
  const { user } = useAuth();
  return (
    <div className="space-y-8">
      <PageHeader title={t("settings")} subtitle={t("settingsSubtitle")} icon={Settings} />
      {user?.must_change_password && (
        <p className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-4 text-sm text-amber-300">{t("mustChangePassword")}</p>
      )}
      <div className="grid gap-6 lg:grid-cols-2">
        <ProfileCard />
        <PasswordCard />
      </div>
    </div>
  );
}

function Saved({ show }: { show: boolean }) {
  const t = useTranslations("App");
  return show ? <p className="rounded-lg bg-emerald-500/10 p-3 text-sm text-emerald-400">{t("savedOk")}</p> : null;
}

function ProfileCard() {
  const { user } = useAuth();
  return user ? <ProfileForm key={user.id} user={user} /> : null;
}

function ProfileForm({ user }: { user: User }) {
  const t = useTranslations("App");
  const switchLocale = useSwitchLocale();
  const setUser = useAuthStore((s) => s.setUser);
  const [form, setForm] = useState({
    first_name: user.first_name,
    last_name: user.last_name,
    preferred_language: (user.preferred_language ?? "ar") as "ar" | "en",
  });
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: async () => (await apiClient.patch("/auth/profile/", form)).data,
    onSuccess: (data) => {
      setUser(data);
      setSaved(true);
      setError(null);
      if (data.preferred_language) switchLocale(data.preferred_language); // the dashboard follows the saved language
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UserCog className="h-5 w-5 text-violet-400" /> {t("myAccount")}</CardTitle>
        <CardDescription>{user?.email}</CardDescription>
      </CardHeader>
      <CardContent>
        <PhotoPicker user={user} />
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setSaved(false); save.mutate(); }}>
          <FormError message={error} />
          <Saved show={saved} />
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("firstName")}><Input required value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></Field>
            <Field label={t("lastName")}><Input required value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></Field>
          </div>
          <Field label={t("notificationLanguage")} hint={t("notificationLanguageHint")}>
            <Select value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value as "ar" | "en" })}>
              <option value="ar">العربية</option>
              <option value="en">English</option>
            </Select>
          </Field>
          <Button type="submit" disabled={save.isPending}>{t("save")}</Button>
        </form>
      </CardContent>
    </Card>
  );
}

const MAX_PHOTO_MB = 3;

function PhotoPicker({ user }: { user: User }) {
  const t = useTranslations("App");
  const setUser = useAuthStore((s) => s.setUser);
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const done = (data: User) => {
    setUser(data);
    setError(null);
  };
  const upload = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("avatar", file);
      return (await apiClient.post("/auth/profile/avatar/", form, { headers: { "Content-Type": "multipart/form-data" } })).data as User;
    },
    onSuccess: done,
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: async () => (await apiClient.delete("/auth/profile/avatar/")).data as User,
    onSuccess: done,
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const pick = (file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_PHOTO_MB * 1024 * 1024) return setError(t("photoTooLarge", { mb: MAX_PHOTO_MB }));
    upload.mutate(file);
  };
  const busy = upload.isPending || remove.isPending;
  return (
    <div className="mb-6 space-y-3 border-b border-white/[0.06] pb-6">
      <div className="flex items-center gap-4">
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={busy}
          className="group relative rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-violet-500"
          title={t("changePhoto")}
        >
          <UserAvatar src={user.avatar} name={user.full_name || user.email} className={`h-20 w-20 text-xl ${busy ? "opacity-50" : ""}`} />
          <span className="on-accent absolute inset-0 flex items-center justify-center rounded-full bg-black/50 text-white opacity-0 transition-opacity group-hover:opacity-100">
            <Camera className="h-5 w-5" />
          </span>
        </button>
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => input.current?.click()}>
              <Camera className="h-4 w-4" /> {user.avatar ? t("changePhoto") : t("uploadPhoto")}
            </Button>
            {user.avatar && (
              <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => remove.mutate()} className="text-red-400 hover:text-red-300">
                <Trash2 className="h-4 w-4" /> {t("removePhoto")}
              </Button>
            )}
          </div>
          <p className="text-xs text-slate-500">{t("photoHint", { mb: MAX_PHOTO_MB })}</p>
        </div>
        <input
          ref={input}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }}
        />
      </div>
      <FormError message={error} />
    </div>
  );
}

function PasswordCard() {
  const t = useTranslations("App");
  const [form, setForm] = useState({ old: "", next: "", confirm: "" });
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: () => {
      if (form.next !== form.confirm) throw new Error(t("passwordsDontMatch"));
      return authService.changePassword(form.old, form.next);
    },
    onSuccess: () => {
      setSaved(true);
      setError(null);
      setForm({ old: "", next: "", confirm: "" });
      const current = useAuthStore.getState().user;
      if (current) useAuthStore.getState().setUser({ ...current, must_change_password: false });
    },
    onError: (e) => setError(e instanceof Error && !("response" in e) ? e.message : apiErrorMessage(e)),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><KeyRound className="h-5 w-5 text-amber-400" /> {t("changePassword")}</CardTitle>
        <CardDescription>{t("changePasswordHint")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setSaved(false); save.mutate(); }}>
          <FormError message={error} />
          <Saved show={saved} />
          <Field label={t("currentPassword")}><Input type="password" required value={form.old} onChange={(e) => setForm({ ...form, old: e.target.value })} autoComplete="current-password" /></Field>
          <Field label={t("newPassword")} hint={t("passwordRules")}><Input type="password" required minLength={10} value={form.next} onChange={(e) => setForm({ ...form, next: e.target.value })} autoComplete="new-password" /></Field>
          <Field label={t("confirmPassword")}><Input type="password" required value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} autoComplete="new-password" /></Field>
          <Button type="submit" disabled={save.isPending}>{t("changePassword")}</Button>
        </form>
      </CardContent>
    </Card>
  );
}
