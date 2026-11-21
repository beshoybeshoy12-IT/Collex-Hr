"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Crosshair, ExternalLink, MapPin, Pencil, Plus, Radar, Trash2, Wifi, type LucideIcon } from "lucide-react";
import { SectionHeader } from "@/components/common/page";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Checkbox, Field, FormError } from "@/components/ui/form";
import { orgService } from "@/services/org";
import { MapPreview } from "./map-preview";
import { apiErrorMessage } from "@/lib/api-error";
import { cn } from "@/lib/utils";
import type { WorkLocation } from "@/types";

export function LocationsTab() {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Partial<WorkLocation> | null>(null);
  const { data, isLoading } = useQuery({ queryKey: ["locations"], queryFn: orgService.locations });
  const remove = useMutation({ mutationFn: orgService.deleteLocation, onSuccess: () => qc.invalidateQueries({ queryKey: ["locations"] }) });
  const add = () => setEditing({ radius_meters: 150, is_active: true, wifi_bssids: [] });

  return (
    <div className="space-y-5">
      <SectionHeader
        icon={MapPin}
        title={t("workLocations")}
        description={t("locationsHelp")}
        actions={<Button onClick={add}><Plus className="h-4 w-4" /> {t("addLocation")}</Button>}
      />
      {isLoading ? (
        <div className="grid gap-5 md:grid-cols-2 2xl:grid-cols-3">
          {[0, 1].map((i) => <div key={i} className="h-80 animate-pulse rounded-2xl bg-white/[0.04]" />)}
        </div>
      ) : !data?.results.length ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-white/10 px-6 py-14 text-center">
          <div className="mb-4 rounded-2xl bg-violet-500/10 p-4 ring-1 ring-violet-500/20"><MapPin className="h-8 w-8 text-violet-400" /></div>
          <p className="mb-5 max-w-md text-sm text-slate-400">{t("noLocationsYet")}</p>
          <Button onClick={add}><Plus className="h-4 w-4" /> {t("addLocation")}</Button>
        </div>
      ) : (
        <div className={cn("grid gap-5", data.results.length > 1 && "md:grid-cols-2 2xl:grid-cols-3")}>
          {data.results.map((l) => (
            <LocationCard
              key={l.id}
              wide={data.results.length === 1}
              location={l}
              onEdit={() => setEditing(l)}
              onDelete={() => window.confirm(t("confirmDelete")) && remove.mutate(l.id)}
            />
          ))}
        </div>
      )}
      {editing && <LocationDialog value={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function LocationCard({
  location: l,
  wide,
  onEdit,
  onDelete,
}: {
  location: WorkLocation;
  wide?: boolean;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const t = useTranslations("App");
  const lat = Number(l.latitude);
  const lng = Number(l.longitude);
  const wifi = l.wifi_bssids?.length ?? 0;

  return (
    <Card className={cn("group flex flex-col overflow-hidden", wide && "md:flex-row", !l.is_active && "opacity-70")}>
      <div
        className={cn(
          "relative h-44 shrink-0 overflow-hidden border-b border-white/[0.06] bg-slate-800",
          wide && "md:h-auto md:min-h-72 md:w-1/2 md:border-b-0 md:border-e xl:w-3/5"
        )}
      >
        <MapPreview lat={lat} lng={lng} radius={l.radius_meters} fitPx={wide ? 170 : 120} className="absolute inset-0" />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-slate-900/60 via-transparent to-transparent" />
      </div>
      <CardContent className={cn("flex flex-1 flex-col gap-4 p-5", wide && "md:p-6")}>
        <div className="min-w-0">
          <div className="flex items-start justify-between gap-3">
            <p className={cn("truncate font-semibold text-white", wide ? "text-lg" : "text-base")} title={l.name}>{l.name}</p>
            <Badge variant={l.is_active ? "success" : "neutral"} className="shrink-0">{l.is_active ? t("active") : t("inactive")}</Badge>
          </div>
          <p className="mt-0.5 truncate text-sm text-slate-400">{l.address || "—"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Chip icon={Radar}>{t("radiusValue", { meters: l.radius_meters })}</Chip>
          <Chip icon={Wifi} muted={!wifi}>{wifi ? t("wifiCount", { count: wifi }) : t("noWifi")}</Chip>
        </div>
        <dl className="grid grid-cols-2 gap-3 rounded-xl bg-white/[0.03] p-3 text-xs">
          <div>
            <dt className="text-slate-500">{t("latitude")}</dt>
            <dd className="mt-0.5 font-mono text-slate-300"><bdi>{lat.toFixed(6)}</bdi></dd>
          </div>
          <div>
            <dt className="text-slate-500">{t("longitude")}</dt>
            <dd className="mt-0.5 font-mono text-slate-300"><bdi>{lng.toFixed(6)}</bdi></dd>
          </div>
        </dl>
        <div className="mt-auto flex items-center gap-2 border-t border-white/[0.06] pt-3">
          <a
            className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs font-medium text-violet-400 hover:bg-violet-500/10"
            href={l.map_url || `https://www.google.com/maps?q=${lat},${lng}`}
            target="_blank"
            rel="noreferrer"
          >
            <ExternalLink className="h-3.5 w-3.5" /> {t("openMap")}
          </a>
          <div className="ms-auto flex gap-1">
            <Button variant="ghost" size="sm" onClick={onEdit}><Pencil className="h-4 w-4" /> {t("edit")}</Button>
            <Button variant="ghost" size="icon" className="hover:bg-red-500/10 hover:text-red-400" aria-label={t("delete")} onClick={onDelete}>
              <Trash2 className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function Chip({ icon: Icon, muted, children }: { icon: LucideIcon; muted?: boolean; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs",
        muted ? "border-white/[0.06] text-slate-500" : "border-violet-500/20 bg-violet-500/10 text-violet-200"
      )}
    >
      <Icon className="h-3.5 w-3.5" />
      {children}
    </span>
  );
}

function LocationDialog({ value, onClose }: { value: Partial<WorkLocation>; onClose: () => void }) {
  const t = useTranslations("App");
  const qc = useQueryClient();
  const [form, setForm] = useState({
    ...value,
    latitude: value.latitude ? String(value.latitude) : "",
    longitude: value.longitude ? String(value.longitude) : "",
    wifi: (value.wifi_bssids ?? []).join(", "),
    map_url: value.map_url ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const [locating, setLocating] = useState(false);
  const [linkState, setLinkState] = useState<"idle" | "reading" | "ok" | "bad">("idle");
  // a Google Maps link (or "lat, lng") pasted → the point
  const readLink = async (url: string) => {
    if (!url.trim()) return setLinkState("idle");
    setLinkState("reading");
    try {
      const p = await orgService.locationFromMapLink(url.trim());
      setForm((f) => ({ ...f, latitude: p.latitude, longitude: p.longitude, map_url: p.url.startsWith("http") ? p.url : f.map_url }));
      setLinkState("ok");
    } catch {
      setLinkState("bad");
    }
  };
  const googleMaps = form.latitude && form.longitude
    ? `https://www.google.com/maps/search/?api=1&query=${form.latitude},${form.longitude}`
    : "https://www.google.com/maps";

  const mutation = useMutation({
    mutationFn: () =>
      orgService.saveLocation({
        id: form.id,
        name: form.name,
        address: form.address ?? "",
        latitude: Number(form.latitude).toFixed(6),
        longitude: Number(form.longitude).toFixed(6),
        radius_meters: Number(form.radius_meters),
        is_active: form.is_active,
        wifi_bssids: form.wifi.split(",").map((s) => s.trim()).filter(Boolean),
        map_url: form.map_url.startsWith("http") ? form.map_url : "",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["locations"] });
      onClose();
    },
    onError: (e) => setError(apiErrorMessage(e)),
  });

  const useCurrentPosition = () => {
    if (!navigator.geolocation) return setError(t("geoUnsupported"));
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((f) => ({ ...f, latitude: pos.coords.latitude.toFixed(6), longitude: pos.coords.longitude.toFixed(6) }));
        setLocating(false);
      },
      () => {
        setError(t("geoDenied"));
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 15000 }
    );
  };

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={form.id ? t("editLocation") : t("addLocation")} description={t("locationDialogHint")}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); mutation.mutate(); }}>
          <FormError message={error} />
          <Field label={t("name")}><Input required value={form.name ?? ""} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label={t("address")}><Input value={form.address ?? ""} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
          <Field label={t("mapLink")} info={t("mapLinkInfo")}
            error={linkState === "bad" ? t("mapLinkBad") : undefined}
            hint={linkState === "reading" ? t("mapLinkReading") : linkState === "ok" ? t("mapLinkOk") : t("mapLinkHint")}>
            <div className="flex gap-2">
              <Input dir="ltr" value={form.map_url} placeholder="https://maps.app.goo.gl/…"
                onChange={(e) => { setForm({ ...form, map_url: e.target.value }); setLinkState("idle"); }}
                onPaste={(e) => { const v = e.clipboardData.getData("text"); setTimeout(() => readLink(v), 0); }}
                onBlur={() => linkState === "idle" && readLink(form.map_url)} />
              <Button type="button" variant="outline" size="sm" className="h-10 shrink-0" asChild>
                <a href={googleMaps} target="_blank" rel="noopener noreferrer"><MapPin className="h-3.5 w-3.5" /> {t("openGoogleMaps")}</a>
              </Button>
            </div>
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("latitude")}><Input required type="number" step="any" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} /></Field>
            <Field label={t("longitude")}><Input required type="number" step="any" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} /></Field>
          </div>
          {form.latitude !== "" && form.longitude !== "" && (
            <MapPreview
              lat={Number(form.latitude)}
              lng={Number(form.longitude)}
              radius={Number(form.radius_meters)}
              fitPx={110}
              className="h-40 rounded-xl border border-white/[0.06]"
            />
          )}
          <Button type="button" variant="outline" size="sm" onClick={useCurrentPosition} disabled={locating}>
            <Crosshair className="h-3.5 w-3.5" /> {locating ? t("locating") : t("useMyLocation")}
          </Button>
          <Field label={t("radiusMeters")} hint={t("radiusHint")}>
            <Input required type="number" min={20} max={5000} value={form.radius_meters ?? 150} onChange={(e) => setForm({ ...form, radius_meters: Number(e.target.value) })} />
          </Field>
          <Field label={t("wifiBssids")} hint={t("wifiBssidsHint")}>
            <Input value={form.wifi} onChange={(e) => setForm({ ...form, wifi: e.target.value })} placeholder="AA:BB:CC:DD:EE:FF" />
          </Field>
          <Checkbox label={t("active")} checked={Boolean(form.is_active)} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          <Button type="submit" className="w-full" disabled={mutation.isPending}>{t("save")}</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
