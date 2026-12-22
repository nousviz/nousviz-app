/**
 * B331: a small confirmation dialog, in the style of the delete-subscription
 * dialog in Settings → Maintenance. Escape and the backdrop cancel; the
 * confirm button shows a busy state while the action runs.
 *
 * Two tones: "danger" (the default; a red confirm button, for deletes and
 * revokes) and "default" (the primary colour, for changes that can be
 * undone). Most callers don't render this directly: `useConfirm()` from
 * ConfirmProvider opens it and resolves to true or false.
 */
import { useEffect, type ReactNode } from "react";
import { AlertTriangle, Info } from "lucide-react";
import { buttonVariants } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

export type ConfirmTone = "danger" | "default";

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Delete",
  busyLabel,
  tone = "danger",
  busy = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: ReactNode;
  confirmLabel?: string;
  /** Shown on the confirm button while `busy`. Default: "Deleting…" for
   *  "Delete", otherwise "Working…". */
  busyLabel?: string;
  tone?: ConfirmTone;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !busy) onCancel(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, busy, onCancel]);

  if (!open) return null;
  const Icon = tone === "danger" ? AlertTriangle : Info;
  return (
    <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
         onClick={() => { if (!busy) onCancel(); }}>
      <div role="alertdialog" aria-modal="true"
           aria-labelledby="confirm-dialog-title" aria-describedby="confirm-dialog-message"
           className="bg-card border border-border rounded-lg p-5 max-w-md w-full space-y-3 shadow-lg"
           onClick={e => e.stopPropagation()}>
        <div className="flex items-start gap-3">
          <Icon className={cn("w-5 h-5 shrink-0 mt-0.5",
            tone === "danger" ? "text-danger-foreground" : "text-info-foreground")} />
          <div className="min-w-0">
            <h3 id="confirm-dialog-title" className="text-sm font-semibold text-foreground">{title}</h3>
            <div id="confirm-dialog-message" className="text-sm text-muted-foreground mt-1 break-words">{message}</div>
          </div>
        </div>
        <div className="flex items-center justify-end gap-2 pt-2">
          {/* Destructive dialogs start on Cancel, so a stray Enter can't
              delete anything; the others start on the confirm button. */}
          <button type="button" onClick={onCancel} disabled={busy} autoFocus={tone === "danger"}
                  className={buttonVariants({ variant: "ghost", size: "sm" })}>
            Cancel
          </button>
          <button type="button" onClick={onConfirm} disabled={busy} autoFocus={tone !== "danger"}
                  className={cn(
                    buttonVariants({ variant: "primary", size: "sm" }),
                    tone === "danger" && "bg-destructive text-destructive-foreground hover:bg-destructive/90",
                  )}>
            {busy ? (busyLabel ?? (confirmLabel === "Delete" ? "Deleting…" : "Working…")) : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
