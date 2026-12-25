/**
 * Asks how to install a utility that offers a choice (manifest
 * `install_modes:`), e.g. ClickHouse on this server or an existing
 * ClickHouse. The first option is pre-selected; the API uses it too when
 * no choice is sent.
 */
import { useState } from "react";
import { Download, Package } from "lucide-react";
import { cn } from "@/lib/utils";

export interface InstallMode {
  value: string;
  label: string;
  description?: string;
}

export default function InstallModePicker({ pluginName, modes, onConfirm, onCancel }: {
  pluginName: string;
  modes: InstallMode[];
  onConfirm: (mode: string) => void;
  onCancel: () => void;
}) {
  const [picked, setPicked] = useState(modes[0]?.value ?? "");
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm"
      onClick={e => { e.stopPropagation(); onCancel(); }}>
      <div role="dialog" aria-modal="true" aria-labelledby="install-mode-title"
        className="bg-card border border-border rounded-xl p-6 max-w-md w-full mx-4 space-y-4"
        onClick={e => e.stopPropagation()}>
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center shrink-0">
            <Package className="w-5 h-5 text-primary" />
          </div>
          <div>
            <h3 id="install-mode-title" className="font-display text-base text-foreground">Install {pluginName}</h3>
            <p className="text-xs text-muted-foreground">Choose how to set it up.</p>
          </div>
        </div>
        <div role="radiogroup" className="space-y-2">
          {modes.map(m => (
            <label key={m.value}
              className={cn(
                "flex gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                picked === m.value ? "border-primary bg-primary/5" : "border-border hover:bg-secondary/50",
              )}>
              <input type="radio" name="install-mode" value={m.value} checked={picked === m.value}
                onChange={() => setPicked(m.value)} className="mt-1 accent-primary" />
              <span className="space-y-1">
                <span className="block text-sm text-foreground font-body">{m.label}</span>
                {m.description && <span className="block text-xs text-muted-foreground leading-relaxed">{m.description}</span>}
              </span>
            </label>
          ))}
        </div>
        <div className="flex items-center gap-3 pt-2">
          <button onClick={onCancel}
            className="flex-1 h-9 rounded-md bg-secondary text-muted-foreground hover:text-foreground text-sm font-body transition-colors">
            Cancel
          </button>
          <button onClick={() => onConfirm(picked)} disabled={!picked}
            className="flex-1 h-9 rounded-md bg-primary text-primary-foreground hover:bg-primary/90 text-sm font-body transition-colors flex items-center justify-center gap-2 disabled:opacity-50">
            <Download className="w-3.5 h-3.5" /> Install
          </button>
        </div>
      </div>
    </div>
  );
}
