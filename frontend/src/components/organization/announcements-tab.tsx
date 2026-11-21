"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Megaphone, Pin, Send, Trash2 } from "lucide-react";
import { EmptyState, LoadingRows, SectionHeader } from "@/components/common/page";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox, Field, FormError, Select, Textarea } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { employeeService } from "@/services/employees";
import { apiErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/utils";

export function AnnouncementsTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["announcements"], queryFn: orgService.announcements });
  const { data: departments } = useQuery({ queryKey: ["departments"], queryFn: employeeService.getDepartments });
  const empty = { title: "", body: "", audience: "ALL" as "ALL" | "DEPARTMENTS", departments: [] as string[], is_pinned: false, send_push: true, notify_web: true };
  const [form, setForm] = useState(empty);
  const [error, setError] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () => orgService.createAnnouncement(form),
    onSuccess: () => {
      setForm(empty);
      setError(null);
      qc.invalidateQueries({ queryKey: ["announcements"] });
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });
  const remove = useMutation({ mutationFn: orgService.deleteAnnouncement, onSuccess: () => qc.invalidateQueries({ queryKey: ["announcements"] }) });

  return (
    <div className="space-y-5">
    <SectionHeader icon={Megaphone} title={t("announcements")} description={t("announcementsHelp")} />
    <div className="grid gap-6 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <CardHeader><CardTitle>{t("newAnnouncement")}</CardTitle></CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
            <FormError message={error} />
            <Field label={t("title")}><Input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
            <Field label={t("message")}><Textarea required rows={5} value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} /></Field>
            <Field label={t("audience")}>
              <Select value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value as "ALL" | "DEPARTMENTS" })}>
                <option value="ALL">{t("everyone")}</option>
                <option value="DEPARTMENTS">{t("selectedDepartments")}</option>
              </Select>
            </Field>
            {form.audience === "DEPARTMENTS" && (
              <div className="flex flex-wrap gap-3">
                {departments?.results.map((d) => (
                  <Checkbox
                    key={d.id}
                    label={d.name}
                    checked={form.departments.includes(d.id)}
                    onChange={(e) =>
                      setForm({ ...form, departments: e.target.checked ? [...form.departments, d.id] : form.departments.filter((x) => x !== d.id) })
                    }
                  />
                ))}
              </div>
            )}
            <div className="flex flex-wrap gap-6">
              <Checkbox label={t("pinned")} checked={form.is_pinned} onChange={(e) => setForm({ ...form, is_pinned: e.target.checked })} />
              <Checkbox label={t("sendPush")} checked={form.send_push} onChange={(e) => setForm({ ...form, send_push: e.target.checked })} />
              <Checkbox label={t("notifyWeb")} checked={form.notify_web} onChange={(e) => setForm({ ...form, notify_web: e.target.checked })} />
            </div>
            <p className="text-xs leading-relaxed text-slate-500">{t("pinnedHint")} {t("announcementOptionsHint")}</p>
            <Button type="submit" className="w-full" disabled={create.isPending}><Send className="h-4 w-4 rtl:rotate-180" /> {t("publish")}</Button>
          </form>
        </CardContent>
      </Card>
      <div className="space-y-3 lg:col-span-3">
        {isLoading ? (
          <LoadingRows />
        ) : !data?.results.length ? (
          <EmptyState message={t("noAnnouncements")} />
        ) : (
          data.results.map((a) => (
            <Card key={a.id}>
              <CardContent className="flex items-start justify-between gap-4 p-5">
                <div className="flex gap-3">
                  <Megaphone className="mt-1 h-5 w-5 shrink-0 text-violet-400" />
                  <div>
                    <p className="flex items-center gap-2 font-medium text-white">{a.is_pinned && <Pin className="h-3.5 w-3.5 text-amber-400" />}{a.title}</p>
                    <p className="mt-1 whitespace-pre-line text-sm text-slate-400">{a.body}</p>
                    <p className="mt-2 text-xs text-slate-600">{formatDate(a.publish_at)} · {a.audience === "ALL" ? t("everyone") : t("selectedDepartments")} · {a.created_by_name}</p>
                  </div>
                </div>
                <Button variant="ghost" size="icon" className="hover:text-red-400" aria-label={t("delete")} onClick={() => window.confirm(t("confirmDelete")) && remove.mutate(a.id)}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
    </div>
  );
}
