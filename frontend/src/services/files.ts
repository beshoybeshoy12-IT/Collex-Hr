/** File downloads from the API (PDF forms, Excel / PDF reports). */

import axios from "axios";
import apiClient from "./api-client";
import { saveBlob } from "@/lib/utils";

export type ExportOutput = "pdf" | "xlsx" | "csv";

function filenameFrom(disposition: string | undefined, fallback: string) {
  const match = disposition?.match(/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i);
  return match ? decodeURIComponent(match[1]) : fallback;
}

/**
 * GET a file and save it. Error bodies come back as Blobs; they are parsed so
 * apiErrorMessage() can show the server's message.
 */
export async function downloadFile(url: string, params: Record<string, unknown>, fallbackName: string) {
  try {
    const response = await apiClient.get(url, { params, responseType: "blob" });
    const disposition = response.headers["content-disposition"];
    saveBlob(response.data, filenameFrom(typeof disposition === "string" ? disposition : undefined, fallbackName),
      String(response.headers["content-type"] ?? ""));
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
      try {
        error.response.data = JSON.parse(await error.response.data.text());
      } catch {
        /* not JSON: keep the generic message */
      }
    }
    throw error;
  }
}

/** Drop empty filter values so they don't reach the API as `?status=`. */
export function cleanParams(params: Record<string, unknown>) {
  return Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ""));
}
