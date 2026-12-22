/**
 * App-wide notifications ("toasts"): a short message in the bottom-right
 * corner after an action, e.g. "Connection deleted" or "Revoke failed".
 *
 *   const toast = useToast();
 *   toast.success("Link revoked");
 *   toast.error("Couldn't delete the connection", "It is still in use.");
 *
 * Success and info close after 4s, errors after 7s; any can be closed by
 * hand. At most three show at once (the oldest goes first). Screen readers
 * announce them through a polite live region. Outside the provider the hook
 * does nothing, so callers never need a guard.
 *
 * Inline messages that belong to one place on the page (a form's own
 * "Saved", a sync card's status) stay where they are; toasts are for
 * actions with no such place, such as deleting a row.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { CheckCircle2, Info, X, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";

type ToastTone = "success" | "error" | "info";

interface ToastItem {
  id: number;
  tone: ToastTone;
  title: string;
  detail?: string;
}

export interface ToastApi {
  success: (title: string, detail?: string) => void;
  error: (title: string, detail?: string) => void;
  info: (title: string, detail?: string) => void;
}

const MAX_TOASTS = 3;
const DURATION_MS: Record<ToastTone, number> = { success: 4000, info: 4000, error: 7000 };

const ToastContext = createContext<ToastApi | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setToasts((list) => list.filter((t) => t.id !== id));
  }, []);

  const push = useCallback((tone: ToastTone, title: string, detail?: string) => {
    const id = nextId.current++;
    setToasts((list) => [...list, { id, tone, title, detail }].slice(-MAX_TOASTS));
  }, []);

  const api = useMemo<ToastApi>(() => ({
    success: (title, detail) => push("success", title, detail),
    error: (title, detail) => push("error", title, detail),
    info: (title, detail) => push("info", title, detail),
  }), [push]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-[60] flex w-[calc(100vw-2rem)] max-w-sm flex-col gap-2 pointer-events-none"
      >
        {toasts.map((t) => (
          <ToastCard key={t.id} toast={t} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

const TONE_STYLE: Record<ToastTone, { icon: typeof Info; iconClass: string }> = {
  success: { icon: CheckCircle2, iconClass: "text-success-foreground" },
  error: { icon: XCircle, iconClass: "text-danger-foreground" },
  info: { icon: Info, iconClass: "text-info-foreground" },
};

function ToastCard({ toast, onDismiss }: { toast: ToastItem; onDismiss: (id: number) => void }) {
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    if (paused) return;
    const t = setTimeout(() => onDismiss(toast.id), DURATION_MS[toast.tone]);
    return () => clearTimeout(t);
  }, [paused, toast.id, toast.tone, onDismiss]);

  const { icon: Icon, iconClass } = TONE_STYLE[toast.tone];
  return (
    <div
      role={toast.tone === "error" ? "alert" : "status"}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      className={cn(
        "pointer-events-auto flex items-start gap-3 rounded-lg border bg-card px-4 py-3 shadow-lg",
        "animate-in fade-in slide-in-from-bottom-2",
        toast.tone === "error" ? "border-danger/30" : "border-border",
      )}
    >
      <Icon className={cn("w-4 h-4 shrink-0 mt-0.5", iconClass)} aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-foreground">{toast.title}</p>
        {toast.detail && <p className="text-xs text-muted-foreground mt-0.5 break-words">{toast.detail}</p>}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        className="shrink-0 rounded-md p-0.5 text-muted-foreground hover:text-foreground hover:bg-secondary/70 transition-colors"
        aria-label="Dismiss notification"
      >
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}

const noop = () => {};
const NOOP_TOAST: ToastApi = { success: noop, error: noop, info: noop };

export function useToast(): ToastApi {
  return useContext(ToastContext) ?? NOOP_TOAST;
}
