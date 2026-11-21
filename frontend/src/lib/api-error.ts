/** Extract a human-readable message from an axios error using the API's error envelope. */
export function apiErrorMessage(err: unknown, fallback?: string): string {
  fallback ??= typeof document !== "undefined" && document.documentElement.lang === "en"
    ? "Something went wrong. Please try again."
    : "حدث خطأ، حاول مرة أخرى.";
  const data = (err as { response?: { data?: unknown } })?.response?.data as
    | { detail?: string; message?: string; error?: { message?: string } }
    | undefined;
  return data?.error?.message || data?.detail || data?.message || fallback;
}
