/**
 * B358: one person's AI access, from System → Users (mcp.manage).
 *
 * On or off, and which of the plugins and MySQL / ClickHouse connections
 * they may use that their AI may use. "All" includes ones added later; picking
 * keeps new plugins away from AI until someone picks them. Also lists the
 * person's connected AI apps, with Disconnect.
 */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2, Sparkles, Unplug, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";
import { relTime, type AiApp } from "@/components/ai/AiIntegrationsPanel";

interface Pick { all: boolean; ids: string[] }
interface Choice { id: string; name: string; engine?: string | null; picked: boolean }
interface Settings {
  user_id: string;
  name?: string | null;
  email: string;
  role: string;
  is_active: boolean;
  ai_access: boolean;
  by_role: boolean;
  plugins: Pick;
  connections: Pick;
  plugin_choices: Choice[];
  connection_choices: Choice[];
  apps: AiApp[];
  api_keys: number;
}

function PickList({ title, empty, choices, value, onChange, disabled, allLabel }: {
  title: string;
  empty: React.ReactNode;
  choices: Choice[];
  value: Pick;
  onChange: (v: Pick) => void;
  disabled: boolean;
  allLabel: string;
}) {
  const toggle = (id: string, on: boolean) =>
    onChange({ all: false, ids: on ? [...value.ids, id] : value.ids.filter(x => x !== id) });
  return (
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-xs font-display uppercase tracking-wider text-muted-foreground">{title}</legend>
      {choices.length === 0 ? (
        <div className="text-xs text-muted-foreground">{empty}</div>
      ) : (
        <>
          <div className="inline-flex rounded-md border border-border p-0.5 bg-background text-xs">
            <button type="button" onClick={() => onChange({ all: false, ids: value.all ? choices.map(c => c.id) : value.ids })}
                    className={cn("px-2.5 py-1 rounded", !value.all ? "bg-secondary text-foreground" : "text-muted-foreground")}>
              Only these
            </button>
            <button type="button" onClick={() => onChange({ all: true, ids: [] })}
                    className={cn("px-2.5 py-1 rounded", value.all ? "bg-secondary text-foreground" : "text-muted-foreground")}>
              {allLabel}
            </button>
          </div>
          <div className="space-y-1 max-h-44 overflow-y-auto pr-1">
            {choices.map(c => (
              <label key={c.id} className={cn("flex items-center gap-2 text-sm", value.all ? "text-muted-foreground" : "text-foreground")}>
                <input type="checkbox" disabled={value.all || disabled}
                       checked={value.all || value.ids.includes(c.id)}
                       onChange={e => toggle(c.id, e.target.checked)} />
                {c.name}
                {c.engine && <span className="text-[10px] text-muted-foreground">{c.engine}</span>}
              </label>
            ))}
          </div>
        </>
      )}
    </fieldset>
  );
}

export default function AiAccessDialog({ userId, onClose, onSaved }: {
  userId: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [data, setData] = useState<Settings | null>(null);
  const [enabled, setEnabled] = useState(false);
  const [plugins, setPlugins] = useState<Pick>({ all: false, ids: [] });
  const [conns, setConns] = useState<Pick>({ all: false, ids: [] });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const apply = (d: Settings) => {
    setData(d);
    setEnabled(d.ai_access);
    setPlugins(d.plugins);
    setConns(d.connections);
  };

  useEffect(() => {
    apiFetch(`/api/ai/users/${encodeURIComponent(userId)}`)
      .then(async r => {
        const d = await r.json().catch(() => null);
        if (!r.ok) throw new Error((d && typeof d.detail === "string" && d.detail) || "Couldn't load AI access.");
        apply(d);
      })
      .catch(e => setError(e instanceof Error ? e.message : "Couldn't load AI access."));
  }, [userId]);

  const save = async () => {
    setBusy(true); setError("");
    const res = await apiFetch(`/api/ai/users/${encodeURIComponent(userId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ai_access: enabled, plugins, connections: conns }),
    });
    const d = await res.json().catch(() => null);
    setBusy(false);
    if (!res.ok) { setError((d && typeof d.detail === "string" && d.detail) || "Couldn't save."); return; }
    apply(d);
    onSaved();
    onClose();
  };

  const disconnect = async (app: AiApp) => {
    await apiFetch(`/api/ai/apps/${app.id}`, { method: "DELETE" });
    if (data) setData({ ...data, apps: data.apps.filter(a => a.id !== app.id) });
  };

  const on = data ? data.by_role || enabled : false;
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-background/80 backdrop-blur-sm"
         role="dialog" aria-modal="true" aria-labelledby="ai-access-title" onClick={() => !busy && onClose()}>
      <div className="bg-card border border-border rounded-lg shadow-xl w-full max-w-lg mx-4 overflow-hidden" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between px-4 py-3 border-b border-border">
          <h3 id="ai-access-title" className="text-sm font-display text-foreground flex items-center gap-2">
            <Sparkles className="w-4 h-4" /> AI access — {data ? data.name || data.email : "…"}
          </h3>
          <button onClick={() => !busy && onClose()} disabled={busy} className="text-muted-foreground hover:text-foreground" aria-label="Close">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="px-4 py-4 space-y-5 max-h-[70vh] overflow-y-auto">
          {!data && !error && <p className="text-xs text-muted-foreground flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" /> Loading…</p>}
          {data && (
            <>
              <label className="flex items-start gap-3">
                <input type="checkbox" className="mt-1" checked={on} disabled={data.by_role || busy}
                       onChange={e => setEnabled(e.target.checked)} />
                <span className="text-sm text-foreground">
                  Can connect AI apps
                  <span className="block text-xs text-muted-foreground">
                    {data.by_role
                      ? `Always on for the ${data.role} role.`
                      : "Claude, ChatGPT, Cursor and other apps, through Settings → AI integrations. They read data and can create dashboards for this person. Turning this off disconnects their apps."}
                  </span>
                </span>
              </label>

              <div className={cn("space-y-5", !on && "opacity-50")}>
                <PickList title="Plugins their AI may use" choices={data.plugin_choices} value={plugins} onChange={setPlugins}
                          disabled={!on || busy} allLabel="All, including new ones"
                          empty="No plugins to offer. A plugin shows here when they can use it and its plugin.yaml allows AI (ai: allowed: true)." />
                <PickList title="Database connections their AI may query" choices={data.connection_choices} value={conns}
                          onChange={setConns} disabled={!on || busy} allLabel="All, including new ones"
                          empty={<>They can't query any MySQL or ClickHouse connection. Grant one on its page under <Link to="/connections" className="text-primary">Connections</Link>.</>} />
              </div>

              <div className="space-y-2">
                <div className="text-xs font-display uppercase tracking-wider text-muted-foreground">Connected apps</div>
                {data.apps.length === 0 ? (
                  <p className="text-xs text-muted-foreground">None signed in.{data.api_keys > 0 && ` ${data.api_keys} API key${data.api_keys === 1 ? "" : "s"}.`}</p>
                ) : (
                  <ul className="divide-y divide-border">
                    {data.apps.map(a => (
                      <li key={a.id} className="py-2 flex items-center gap-2 text-sm">
                        <span className="flex-1 min-w-0 truncate text-foreground">{a.name}</span>
                        <span className="text-xs text-muted-foreground">used {relTime(a.last_used_at)}</span>
                        <button onClick={() => disconnect(a)} className="h-7 px-2 rounded text-xs text-muted-foreground hover:text-destructive hover:bg-destructive/10 flex items-center gap-1">
                          <Unplug className="w-3 h-3" /> Disconnect
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
          {error && <p role="alert" className="text-xs text-danger-foreground">{error}</p>}
        </div>

        <div className="px-4 py-3 border-t border-border flex items-center justify-end gap-2">
          <button onClick={onClose} disabled={busy} className="h-8 px-3 rounded-md text-xs text-muted-foreground hover:text-foreground">Cancel</button>
          <button onClick={save} disabled={busy || !data}
                  className="h-8 px-4 rounded-md bg-primary text-primary-foreground text-xs font-medium hover:bg-primary/90 disabled:opacity-50 flex items-center gap-1.5">
            {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />} Save
          </button>
        </div>
      </div>
    </div>
  );
}
