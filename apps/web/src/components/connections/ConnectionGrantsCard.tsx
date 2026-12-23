/**
 * B358: who besides admins may query an external database connection
 * (MySQL, ClickHouse) — through /api/query and AI tools. New and existing
 * connections are admin-only until granted here.
 */
import { useCallback, useEffect, useState } from "react";
import { Loader2, Plus, ShieldCheck, X } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface Grant { principal_type: "user" | "role"; principal: string; label?: string | null }
interface UserLite { id: string; email: string; name?: string | null; role: string; is_active?: boolean }

const ROLE_CHOICES = ["viewer", "analyst"];

export default function ConnectionGrantsCard({ connectionId }: { connectionId: string }) {
  const [engine, setEngine] = useState<string | null>(null);
  const [grants, setGrants] = useState<Grant[]>([]);
  const [users, setUsers] = useState<UserLite[]>([]);
  const [adding, setAdding] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const res = await apiFetch(`/api/connections/${encodeURIComponent(connectionId)}/grants`);
    if (!res.ok) return;
    const d = await res.json();
    setEngine(d.engine);
    setGrants(d.grants);
  }, [connectionId]);

  useEffect(() => {
    load();
    apiFetch("/api/auth/users").then(r => (r.ok ? r.json() : { users: [] })).then(d => setUsers(d.users || [])).catch(() => {});
  }, [load]);

  const save = async (next: Grant[]) => {
    setBusy(true); setError("");
    const res = await apiFetch(`/api/connections/${encodeURIComponent(connectionId)}/grants`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ grants: next.map(g => ({ principal_type: g.principal_type, principal: g.principal })) }),
    });
    const d = await res.json().catch(() => null);
    setBusy(false);
    if (!res.ok) { setError((d && typeof d.detail === "string" && d.detail) || "Couldn't save."); return; }
    setGrants(d.grants);
    setAdding("");
  };

  if (!engine || engine === "postgres") return null;

  const has = (t: string, p: string) => grants.some(g => g.principal_type === t && g.principal === p);
  const choices = [
    ...ROLE_CHOICES.filter(r => !has("role", r)).map(r => ({ value: `role:${r}`, label: `Everyone with the ${r} role` })),
    ...users.filter(u => u.is_active !== false && !["admin", "superadmin"].includes(u.role) && !has("user", u.id))
      .map(u => ({ value: `user:${u.id}`, label: `${u.name || u.email} (${u.role})` })),
  ];

  return (
    <div className="bg-card rounded-lg border border-border p-5 space-y-3">
      <div>
        <h3 className="text-sm font-display text-foreground flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-muted-foreground" /> Who can query</h3>
        <p className="text-xs text-muted-foreground mt-0.5">
          Admins always can. Anyone else needs a grant here, for the Query page and for AI apps. A person's AI also needs the connection picked for it (System → Users, AI button).
        </p>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {grants.length === 0 && <span className="text-xs text-muted-foreground">Admins only</span>}
        {grants.map(g => (
          <span key={`${g.principal_type}:${g.principal}`} className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-md bg-secondary text-foreground">
            {g.principal_type === "role" ? `Role: ${g.principal}` : g.label || g.principal}
            <button aria-label={`Remove ${g.label || g.principal}`} disabled={busy}
                    onClick={() => save(grants.filter(x => !(x.principal_type === g.principal_type && x.principal === g.principal)))}
                    className="text-muted-foreground hover:text-destructive"><X className="w-3 h-3" /></button>
          </span>
        ))}
      </div>
      {choices.length > 0 && (
        <div className="flex items-center gap-2">
          <select value={adding} onChange={e => setAdding(e.target.value)} aria-label="Grant access to"
                  className="flex-1 rounded-md border border-border bg-background px-3 py-1.5 text-sm text-foreground">
            <option value="">Grant access to…</option>
            {choices.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
          <button disabled={!adding || busy}
                  onClick={() => {
                    const [t, ...rest] = adding.split(":");
                    save([...grants, { principal_type: t as Grant["principal_type"], principal: rest.join(":") }]);
                  }}
                  className="h-8 px-3 rounded-md bg-primary text-primary-foreground text-xs disabled:opacity-50 flex items-center gap-1">
            {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />} Grant
          </button>
        </div>
      )}
      {error && <p role="alert" className="text-xs text-danger-foreground">{error}</p>}
    </div>
  );
}
