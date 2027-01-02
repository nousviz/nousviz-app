import type { HttpMethod } from "./types";

const STYLES: Record<HttpMethod, string> = {
  get: "bg-success/15 text-success-foreground border-success/30",
  post: "bg-info/15 text-info-foreground border-info/30",
  put: "bg-warning/15 text-warning-foreground border-warning/30",
  patch: "bg-warning/15 text-warning-foreground border-warning/30",
  delete: "bg-danger/15 text-danger-foreground border-danger/30",
};

export default function MethodBadge({ method, size = "sm" }: { method: HttpMethod; size?: "sm" | "xs" }) {
  const cls = STYLES[method] ?? "bg-secondary text-muted-foreground border-border";
  const sizeCls =
    size === "xs"
      ? "text-[11px] px-1.5 py-0.5 min-w-[42px]"
      : "text-xs px-2 py-0.5 min-w-[52px]";
  return (
    <span
      className={`inline-flex items-center justify-center rounded-md border font-medium uppercase tracking-wide ${sizeCls} ${cls}`}
    >
      {method}
    </span>
  );
}
