/**
 * App-wide confirmation dialog, replacing the browser's confirm() box.
 *
 *   const confirm = useConfirm();
 *   if (!(await confirm({ title: "Delete this connection?",
 *                         message: "Dashboards that use it stop loading.",
 *                         confirmLabel: "Delete" }))) return;
 *
 * One dialog at a time: a second request while one is open resolves the
 * first as cancelled. Outside the provider (a test, or a component rendered
 * on its own) the hook falls back to window.confirm, so callers never need
 * a guard.
 */
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { ConfirmDialog, type ConfirmTone } from "./ConfirmDialog";

export interface ConfirmOptions {
  title: string;
  message?: ReactNode;
  /** Text of the confirm button, e.g. "Delete", "Revoke", "Continue". */
  confirmLabel?: string;
  /** "danger" (default): red confirm button. "default": primary colour. */
  tone?: ConfirmTone;
}

type ConfirmFn = (options: ConfirmOptions) => Promise<boolean>;

const ConfirmContext = createContext<ConfirmFn | null>(null);

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [options, setOptions] = useState<ConfirmOptions | null>(null);
  const resolver = useRef<((ok: boolean) => void) | null>(null);

  const settle = useCallback((ok: boolean) => {
    resolver.current?.(ok);
    resolver.current = null;
    setOptions(null);
  }, []);

  const confirm = useCallback<ConfirmFn>((next) => {
    resolver.current?.(false);
    setOptions(next);
    return new Promise<boolean>((resolve) => { resolver.current = resolve; });
  }, []);

  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      <ConfirmDialog
        open={options !== null}
        title={options?.title ?? ""}
        message={options?.message ?? null}
        confirmLabel={options?.confirmLabel ?? "Confirm"}
        tone={options?.tone ?? "danger"}
        onConfirm={() => settle(true)}
        onCancel={() => settle(false)}
      />
    </ConfirmContext.Provider>
  );
}

function fallbackConfirm({ title, message }: ConfirmOptions): Promise<boolean> {
  const text = typeof message === "string" ? `${title}\n\n${message}` : title;
  return Promise.resolve(window.confirm(text));
}

export function useConfirm(): ConfirmFn {
  return useContext(ConfirmContext) ?? fallbackConfirm;
}
