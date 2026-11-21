"use client";

import { useState } from "react";
import { cn, getInitials } from "@/lib/utils";
import { mediaUrl } from "@/lib/media";

/** Round photo, or initials on the brand gradient when there is no photo (or it fails to load). */
export function UserAvatar({
  src,
  name,
  className,
}: {
  src?: string | null;
  name: string;
  className?: string;
}) {
  const url = mediaUrl(src);
  const [failed, setFailed] = useState<string | null>(null);
  const showImage = url && failed !== url;
  return (
    <div
      className={cn(
        "on-accent flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full bg-gradient-to-br from-violet-500 to-indigo-600 text-xs font-bold text-white shadow-lg shadow-violet-500/20",
        className
      )}
    >
      {showImage ? (
        // eslint-disable-next-line @next/next/no-img-element -- media is served by the API, not Next
        <img src={url} alt={name} className="h-full w-full object-cover" onError={() => setFailed(url)} />
      ) : (
        getInitials(name) || "?"
      )}
    </div>
  );
}
