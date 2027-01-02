/**
 * The message to show for a failed API response: the API's `detail` when it
 * sent one (a string, or FastAPI's list of validation errors), otherwise
 * "The server answered 503." so the user still learns something.
 */
export async function apiErrorMessage(res: Response): Promise<string> {
  try {
    const body = await res.clone().json();
    const detail = body?.detail;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length) {
      return detail.map((d) => (typeof d === "string" ? d : d?.msg)).filter(Boolean).join("; ")
        || `The server answered ${res.status}.`;
    }
  } catch { /* not JSON */ }
  return `The server answered ${res.status}.`;
}
