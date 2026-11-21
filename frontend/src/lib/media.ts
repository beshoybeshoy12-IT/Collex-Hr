const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

/** Backend origin, for media paths returned as "/media/..." (no request context on the server). */
const API_ORIGIN = API_URL.replace(/\/api\/v\d+\/?$/, "");

export function mediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  return /^https?:\/\//.test(path) ? path : `${API_ORIGIN}${path.startsWith("/") ? "" : "/"}${path}`;
}
