"use client";

import { cn } from "@/lib/utils";

const TILE = 256;
// Horizontal reach of the tile grid around the centre (px); wide enough for any card
const REACH_X = 1100;
const REACH_Y = 420;

/** Ground resolution (m/px) of a Web-Mercator zoom level at a latitude. */
const metersPerPixel = (lat: number, z: number) => (156543.03392 * Math.cos((lat * Math.PI) / 180)) / 2 ** z;

function project(lat: number, lng: number, z: number) {
  const scale = TILE * 2 ** z;
  const r = (lat * Math.PI) / 180;
  return {
    x: ((lng + 180) / 360) * scale,
    y: ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * scale,
  };
}

/**
 * Static OpenStreetMap preview of a geofence: tiles centred on the point and
 * the punch radius drawn to scale. No map library, no iframe.
 */
export function MapPreview({
  lat,
  lng,
  radius,
  fitPx = 150,
  className,
}: {
  lat: number;
  lng: number;
  radius: number;
  /** Target circle diameter in px; the zoom level is chosen to get close to it. */
  fitPx?: number;
  className?: string;
}) {
  const valid = Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) < 85 && Math.abs(lng) <= 180;
  if (!valid) return <div className={cn("bg-slate-800", className)} />;

  const r = Math.max(radius || 0, 10);
  let z = 18;
  while (z > 3 && (2 * r) / metersPerPixel(lat, z) > fitPx) z--;
  const diameter = (2 * r) / metersPerPixel(lat, z);
  const { x, y } = project(lat, lng, z);
  const n = 2 ** z;

  const tiles: { key: string; src: string; left: number; top: number }[] = [];
  for (let ty = Math.floor((y - REACH_Y) / TILE); ty <= Math.floor((y + REACH_Y) / TILE); ty++) {
    if (ty < 0 || ty >= n) continue;
    for (let tx = Math.floor((x - REACH_X) / TILE); tx <= Math.floor((x + REACH_X) / TILE); tx++) {
      const wrapped = ((tx % n) + n) % n;
      tiles.push({
        key: `${tx}/${ty}`,
        src: `https://tile.openstreetmap.org/${z}/${wrapped}/${ty}.png`,
        left: tx * TILE - x,
        top: ty * TILE - y,
      });
    }
  }

  return (
    <div dir="ltr" className={cn("map-frame relative overflow-hidden bg-[#1d2433]", className)}>
      <div className="map-tiles absolute left-1/2 top-1/2 [filter:invert(0.92)_hue-rotate(180deg)_saturate(0.6)_brightness(0.9)]">
        {tiles.map((t) => (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={t.key}
            src={t.src}
            alt=""
            loading="lazy"
            draggable={false}
            className="absolute max-w-none select-none"
            style={{ left: t.left, top: t.top, width: TILE, height: TILE }}
          />
        ))}
      </div>
      <div
        className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-violet-400/90 bg-violet-500/20 shadow-[0_0_40px_rgba(139,92,246,0.35)]"
        style={{ width: diameter, height: diameter }}
      />
      <div className="absolute left-1/2 top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-violet-500 shadow-lg" />
      <span className="absolute bottom-1 right-1.5 rounded bg-slate-950/60 px-1.5 py-0.5 text-[10px] text-slate-400">
        © OpenStreetMap
      </span>
    </div>
  );
}
