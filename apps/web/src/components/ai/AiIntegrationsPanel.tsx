/**
 * B358: Settings → AI integrations — use NousViz data from Claude, ChatGPT,
 * Cursor and other AI apps over MCP.
 *
 * One server URL; pick an app and follow its own way in: a button that adds
 * NousViz to the app (Cursor, VS Code), a button that opens the app's
 * settings to paste the URL (Claude, ChatGPT), or a command. Signing in is
 * the default; apps that can't sign in, and servers without https, use one
 * of your API keys from Settings → Security. The panel checks whether each
 * app can reach this server and says so up front, instead of leaving a
 * connector that silently fails.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle, Bot, Check, CheckCircle2, Copy, ExternalLink, KeyRound, Loader2, Lock, Plug, RefreshCw,
  ShieldCheck, Unplug, XCircle,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import {
  AI_CLIENTS, GROUPS, availability, type AiClient, type AuthMode, type ClientGroup, type Reachability,
} from "@/lib/ai-clients";
import { AI_CLIENT_ICONS } from "@/lib/ai-client-icons";
import { ClientMark } from "./ClientMark";

interface PluginRef { id: string; name: string }
interface ConnectionRef { id: string; name: string; engine: string }
interface ConnectInfo {
  mcp_url: string;
  base_url: string;
  reachability: Reachability;
  mcp_enabled: boolean;
  ai_access: boolean;
  can_manage: boolean;
  plugins: PluginRef[];
  connections: ConnectionRef[];
  api_keys: number;
}
export interface AiApp {
  id: string;
  name: string;
  client_kind: string;
  verified_host?: string | null;
  scopes: string[];
  created_at: string;
  last_used_at?: string | null;
  /** The server's NOUSVIZ_AI_CONNECTION_MAX_DAYS after sign-in; absent: never. */
  expires_at?: string | null;
}

/** " · reconnect in 5 d" (warned within 7 days), " · expired", or nothing. */
function connectionExpiry(iso?: string | null): { text: string; warn: boolean } | null {
  if (!iso) return null;
  const days = Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
  if (days <= 0) return { text: "expired: connect it again", warn: true };
  return { text: `expires in ${days} d`, warn: days <= 7 };
}

export const API_KEYS_PATH = "/settings/security#api-keys";

// ── Small pieces ─────────────────────────────────────────────────────────

export function CopyField({ value, multiline = false, label }: { value: string; multiline?: boolean; label?: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* clipboard blocked: the text is selectable */ }
  };
  return (
    <div className="relative group">
      {multiline ? (
        <pre className="text-xs font-mono-deck bg-background border border-border rounded-md p-3 pr-12 overflow-x-auto whitespace-pre text-foreground">{value}</pre>
      ) : (
        <div className="text-xs font-mono-deck bg-background border border-border rounded-md px-3 py-2 pr-12 overflow-x-auto whitespace-nowrap text-foreground">{value}</div>
      )}
      <button
        type="button"
        onClick={copy}
        aria-label={label ? `Copy ${label}` : "Copy"}
        className="absolute top-1.5 right-1.5 h-7 px-2 rounded bg-secondary hover:bg-secondary/80 text-muted-foreground hover:text-foreground text-[11px] flex items-center gap-1"
      >
        {copied ? <Check className="w-3 h-3 text-success-foreground" /> : <Copy className="w-3 h-3" />}
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}

function Chip({ ok, children, title }: { ok: boolean | null; children: React.ReactNode; title?: string }) {
  return (
    <span title={title} className={cn(
      "inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full border",
      ok === true && "bg-emerald-500/10 text-success-foreground border-emerald-500/20",
      ok === false && "bg-amber-500/10 text-warning-foreground border-amber-500/20",
      ok === null && "bg-secondary text-muted-foreground border-border",
    )}>
      {ok === true ? <CheckCircle2 className="w-3 h-3" /> : ok === false ? <AlertTriangle className="w-3 h-3" /> : null}
      {children}
    </span>
  );
}

/** The app's logo on a neutral tile (monochrome logos follow the theme). */
export { ClientMark };

export function relTime(iso?: string | null): string {
  if (!iso) return "never";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

// ── API key for apps that can't sign in ──────────────────────────────────

function ApiKeyStep({ keys, value, onChange }: { keys: number; value: string; onChange: (v: string) => void }) {
  return (
    <div className="rounded-lg border border-border bg-background/50 p-4 space-y-3">
      <div className="flex items-start gap-2">
        <KeyRound className="w-4 h-4 text-primary mt-0.5 shrink-0" />
        <div className="text-sm text-foreground space-y-1">
          <p>Connect with one of your NousViz API keys. The same key works in every AI app.</p>
          <p className="text-xs text-muted-foreground">
            {keys > 0 ? `You have ${keys} API key${keys === 1 ? "" : "s"}. ` : "You don't have an API key yet. "}
            Keys are shown once, when created, and don't expire: revoke one in Settings → Security to stop it.
          </p>
        </div>
      </div>
      <Link to={API_KEYS_PATH}
            className="inline-flex items-center gap-2 h-9 px-4 rounded-md bg-primary/10 text-primary hover:bg-primary/20 text-sm">
        <KeyRound className="w-4 h-4" /> {keys > 0 ? "Manage API keys" : "Create an API key"}
      </Link>
      <label className="block space-y-1">
        <span className="text-xs text-muted-foreground">Paste a key to fill it into the steps below (it stays in this page)</span>
        <input type="password" value={value} onChange={e => onChange(e.target.value.trim())} autoComplete="off"
               spellCheck={false} placeholder="nv_…" aria-label="API key to fill in"
               className="w-full rounded-md border border-border bg-background px-3 py-1.5 text-sm font-mono-deck text-foreground" />
      </label>
    </div>
  );
}

// ── One app's setup ──────────────────────────────────────────────────────

function ClientPanel({ client, info }: { client: AiClient; info: ConnectInfo }) {
  const avail = availability(client, info.reachability);
  const canSignin = client.signin && info.reachability.oauth && !(client.cloud && !info.reachability.cloud_apps);
  const [mode, setMode] = useState<AuthMode>(avail.ok ? avail.mode : "signin");
  const [key, setKey] = useState("");
  useEffect(() => { setMode(avail.ok ? avail.mode : "signin"); }, [client.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!avail.ok) {
    return (
      <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4 space-y-2">
        <div className="flex items-center gap-2 text-sm text-warning-foreground"><Lock className="w-4 h-4" /> Not available on this server</div>
        <p className="text-sm text-muted-foreground">{avail.reason}</p>
        {client.docs && <a href={client.docs} target="_blank" rel="noreferrer" className="text-xs text-primary inline-flex items-center gap-1">How {client.name} connects <ExternalLink className="w-3 h-3" /></a>}
      </div>
    );
  }

  const valid = key.startsWith("nv_") && key.length > 20;
  const setup = client.setup({ mcpUrl: info.mcp_url, mode, key: mode === "key" && valid ? key : undefined });
  const link = setup.installLink;
  // An install link carries the key: wait for a real one.
  const linkBlocked = !!link && link.adds && mode === "key" && !valid;
  return (
    <div className="space-y-4">
      {canSignin && client.key && (
        <div className="inline-flex rounded-md border border-border p-0.5 bg-background" role="tablist" aria-label="How to connect">
          {(["signin", "key"] as AuthMode[]).map(m => (
            <button key={m} role="tab" aria-selected={mode === m} onClick={() => setMode(m)}
                    className={cn("px-3 py-1 rounded text-xs", mode === m ? "bg-secondary text-foreground" : "text-muted-foreground hover:text-foreground")}>
              {m === "signin" ? "Sign in (recommended)" : "API key"}
            </button>
          ))}
        </div>
      )}
      {avail.note && mode === "key" && !canSignin && (
        <p className="text-xs text-muted-foreground flex items-center gap-1.5"><Lock className="w-3 h-3" /> {avail.note}</p>
      )}

      {mode === "key" && <ApiKeyStep keys={info.api_keys} value={key} onChange={setKey} />}

      {link && (
        <div className="flex items-center gap-3 flex-wrap">
          <a href={linkBlocked ? undefined : link.href}
             {...(link.adds ? {} : { target: "_blank", rel: "noreferrer" })}
             aria-disabled={linkBlocked}
             className={cn("inline-flex items-center gap-2 h-10 px-5 rounded-md text-sm font-body transition-colors",
               linkBlocked ? "bg-secondary text-muted-foreground cursor-not-allowed" : "bg-primary text-primary-foreground hover:bg-primary/90")}>
            <ClientMarkInline id={client.id} />
            {link.label}
            {!link.adds && <ExternalLink className="w-3.5 h-3.5" />}
          </a>
          {linkBlocked && <span className="text-xs text-muted-foreground">Paste your API key above first.</span>}
          {link.adds && !linkBlocked && <span className="text-xs text-muted-foreground">Opens {client.name} and adds NousViz.</span>}
        </div>
      )}

      <ol className="space-y-1.5 list-decimal pl-5 text-sm text-foreground">
        {setup.steps.map((s, i) => <li key={i}>{s}</li>)}
      </ol>

      {setup.snippets.map((sn, i) => (
        <div key={i} className="space-y-1">
          <div className="text-xs text-muted-foreground">{sn.label}{sn.where && <> · <span className="font-mono-deck">{sn.where}</span></>}</div>
          <CopyField value={sn.value} multiline={sn.kind === "file"} label={sn.label} />
        </div>
      ))}

      {client.docs && (
        <a href={client.docs} target="_blank" rel="noreferrer" className="text-xs text-primary inline-flex items-center gap-1">
          {client.name} docs <ExternalLink className="w-3 h-3" />
        </a>
      )}
    </div>
  );
}

function ClientMarkInline({ id }: { id: string }) {
  const icon = AI_CLIENT_ICONS[id];
  if (!icon) return <Plug className="w-4 h-4" />;
  return (
    <span className="h-5 w-5 rounded bg-white flex items-center justify-center text-black">
      <svg viewBox={icon.viewBox} aria-hidden="true" fillRule={icon.fillRule as "evenodd" | undefined}
           fill={icon.mono ? "currentColor" : undefined} className="h-3.5 w-3.5"
           dangerouslySetInnerHTML={{ __html: icon.body }} />
    </span>
  );
}

// ── Connection check ─────────────────────────────────────────────────────

type CheckState = { name: string; ok: boolean | null; detail?: string };

async function runChecks(): Promise<CheckState[]> {
  const out: CheckState[] = [];
  const get = async (path: string) => {
    try {
      const r = await fetch(path, { cache: "no-store" });
      const ct = r.headers.get("content-type") || "";
      return { ok: r.ok && ct.includes("json"), status: r.status };
    } catch { return { ok: false, status: 0 }; }
  };
  const prm = await get("/.well-known/oauth-protected-resource/mcp");
  out.push({ name: "Sign-in discovery (resource)", ok: prm.ok, detail: prm.ok ? undefined : `HTTP ${prm.status}: the web server must pass /.well-known/oauth-* to the API` });
  const asm = await get("/.well-known/oauth-authorization-server");
  out.push({ name: "Sign-in discovery (server)", ok: asm.ok, detail: asm.ok ? undefined : `HTTP ${asm.status}` });
  try {
    const r = await fetch("/mcp", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const challenge = r.headers.get("www-authenticate") || "";
    out.push({ name: "MCP server", ok: r.status === 401 && challenge.includes("resource_metadata"),
               detail: r.status === 401 ? undefined : `HTTP ${r.status}: the web server must pass /mcp to the API` });
  } catch {
    out.push({ name: "MCP server", ok: false, detail: "unreachable" });
  }
  return out;
}

// ── Panel ────────────────────────────────────────────────────────────────

export default function AiIntegrationsPanel() {
  const [info, setInfo] = useState<ConnectInfo | null>(null);
  const [apps, setApps] = useState<AiApp[]>([]);
  const [error, setError] = useState("");
  const [group, setGroup] = useState<ClientGroup>("coding");
  const [clientId, setClientId] = useState<string>("claude-code");
  const [checks, setChecks] = useState<CheckState[] | null>(null);
  const [checking, setChecking] = useState(false);
  const [revoke, setRevoke] = useState<AiApp | null>(null);
  const [revoking, setRevoking] = useState(false);

  const load = useCallback(async () => {
    try {
      const [ci, ap] = await Promise.all([apiFetch("/api/ai/connect"), apiFetch("/api/ai/apps")]);
      if (!ci.ok) throw new Error("Couldn't load AI integrations.");
      const data: ConnectInfo = await ci.json();
      setInfo(data);
      if (ap.ok) setApps((await ap.json()).apps);
      // Open on a group that can actually connect from here.
      setGroup(g => (g === "coding" && data.reachability.cloud_apps ? "assistant" : g));
      setClientId(c => (c === "claude-code" && data.reachability.cloud_apps ? "claude" : c));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't load AI integrations.");
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const clients = useMemo(() => AI_CLIENTS.filter(c => c.group === group), [group]);
  const client = AI_CLIENTS.find(c => c.id === clientId) ?? clients[0];

  const check = async () => {
    setChecking(true);
    setChecks(await runChecks());
    setChecking(false);
  };

  const doRevoke = async () => {
    if (!revoke) return;
    setRevoking(true);
    await apiFetch(`/api/ai/apps/${revoke.id}`, { method: "DELETE" });
    setRevoking(false);
    setRevoke(null);
    load();
  };

  if (error) return <p className="text-sm text-danger-foreground">{error}</p>;
  if (!info) {
    return <div className="flex items-center gap-2 text-sm text-muted-foreground"><Loader2 className="w-4 h-4 animate-spin" /> Loading…</div>;
  }

  const reach = info.reachability;
  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h2 className="font-display text-lg text-foreground">AI integrations</h2>
          <p className="text-sm text-muted-foreground font-body mt-0.5 max-w-2xl">
            Ask questions about your NousViz data from Claude, ChatGPT, Cursor and other AI apps, through the NousViz MCP server. Apps connect as you: they read your data and can create dashboards for you.
          </p>
        </div>
        {info.can_manage && (
          <Link to="/system/users" className="h-9 px-4 rounded-md bg-secondary hover:bg-secondary/80 text-sm text-muted-foreground hover:text-foreground flex items-center gap-2">
            <ShieldCheck className="w-4 h-4" /> Who has AI access
          </Link>
        )}
      </div>

      {!info.mcp_enabled && (
        <div role="alert" className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4 text-sm text-warning-foreground flex items-center gap-2">
          <AlertTriangle className="w-4 h-4" /> AI integrations are turned off on this server (NOUSVIZ_MCP=off).
        </div>
      )}

      {!info.ai_access ? (
        <div className="bg-card rounded-lg border border-border p-6 space-y-2">
          <div className="flex items-center gap-2 text-sm text-foreground"><Lock className="w-4 h-4 text-muted-foreground" /> You don't have AI access yet</div>
          <p className="text-sm text-muted-foreground">A superadmin decides who can connect AI apps, and to which plugins. Ask yours to turn it on for you in System → Users.</p>
        </div>
      ) : (
        <>
          {/* Server + what AI sees */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="bg-card rounded-lg border border-border p-5 space-y-3">
              <div className="text-xs font-display uppercase tracking-wider text-muted-foreground">Server URL</div>
              <CopyField value={info.mcp_url} label="server URL" />
              <div className="flex flex-wrap gap-1.5">
                <Chip ok={reach.https} title={reach.https ? undefined : "Signing in needs https (or this machine)."}>{reach.https ? "HTTPS" : "No HTTPS"}</Chip>
                <Chip ok={reach.cloud_apps}>{reach.cloud_apps ? "Claude & ChatGPT can reach it" : "Not reachable by Claude & ChatGPT"}</Chip>
                <Chip ok={reach.oauth ? true : null}>{reach.oauth ? "Sign-in available" : "API keys only"}</Chip>
              </div>
              {!reach.cloud_apps && (
                <p className="text-xs text-muted-foreground">
                  {reach.host_kind === "public"
                    ? "Put NousViz behind https so cloud assistants can connect."
                    : "This address only works on your network. Coding tools on this network can connect; cloud assistants need NousViz on a public https address."}
                </p>
              )}
              <div className="flex items-center gap-2 pt-1">
                <button onClick={check} disabled={checking}
                        className="h-8 px-3 rounded-md bg-secondary hover:bg-secondary/80 text-xs text-muted-foreground hover:text-foreground flex items-center gap-1.5">
                  {checking ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />} Test connection
                </button>
              </div>
              {checks && (
                <ul className="space-y-1">
                  {checks.map(c => (
                    <li key={c.name} className="text-xs flex items-start gap-1.5">
                      {c.ok ? <CheckCircle2 className="w-3.5 h-3.5 text-success-foreground shrink-0 mt-px" /> : <XCircle className="w-3.5 h-3.5 text-danger-foreground shrink-0 mt-px" />}
                      <span className="text-foreground">{c.name}</span>
                      {c.detail && <span className="text-muted-foreground">— {c.detail}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="bg-card rounded-lg border border-border p-5 space-y-3">
              <div className="text-xs font-display uppercase tracking-wider text-muted-foreground">What your AI can use</div>
              {info.plugins.length === 0 && info.connections.length === 0 ? (
                <div className="text-sm text-muted-foreground space-y-1">
                  <p>Nothing yet. A plugin has to be picked for your AI, and its plugin.yaml has to allow AI (ai: allowed: true).</p>
                  {info.can_manage
                    ? <Link to="/system/users" className="text-primary text-sm">Pick them in System → Users (AI button on your row)</Link>
                    : <p>Ask a superadmin to pick the plugins you need.</p>}
                </div>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {info.plugins.map(p => <span key={p.id} className="text-xs px-2 py-1 rounded-md bg-secondary text-foreground">{p.name}</span>)}
                  {info.connections.map(c => <span key={c.id} className="text-xs px-2 py-1 rounded-md bg-blue-500/10 text-info-foreground">{c.name} · {c.engine}</span>)}
                </div>
              )}
              <p className="text-xs text-muted-foreground">Never more than you can see yourself. Besides reading, they can only create dashboards.</p>
            </div>
          </div>

          {/* Pick an app */}
          <div className="bg-card rounded-lg border border-border">
            <div className="flex items-center gap-1 px-3 pt-3 border-b border-border overflow-x-auto" role="tablist" aria-label="App type">
              {GROUPS.map(g => (
                <button key={g.id} role="tab" aria-selected={group === g.id}
                        onClick={() => { setGroup(g.id); setClientId(AI_CLIENTS.find(c => c.group === g.id)!.id); }}
                        className={cn("px-3 py-2 text-sm border-b-2 -mb-px whitespace-nowrap",
                          group === g.id ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
                  {g.label} <span className="text-xs text-muted-foreground hidden sm:inline">· {g.hint}</span>
                </button>
              ))}
            </div>
            <div className="grid md:grid-cols-[260px_1fr]">
              <div className="p-3 space-y-1 border-b md:border-b-0 md:border-r border-border">
                {clients.map(c => {
                  const a = availability(c, reach);
                  return (
                    <button key={c.id} onClick={() => setClientId(c.id)}
                            className={cn("w-full flex items-center gap-3 p-2 rounded-md text-left transition-colors",
                              client.id === c.id ? "bg-secondary" : "hover:bg-secondary/50")}>
                      <ClientMark client={c} />
                      <div className="min-w-0 flex-1">
                        <div className="text-sm text-foreground truncate">{c.name}</div>
                        <div className="text-[11px] text-muted-foreground truncate">{a.ok ? c.blurb : "Needs public https"}</div>
                      </div>
                      {!a.ok && <Lock className="w-3.5 h-3.5 text-muted-foreground shrink-0" />}
                    </button>
                  );
                })}
              </div>
              <div className="p-5 space-y-4 min-w-0">
                <div className="flex items-center gap-3">
                  <ClientMark client={client} size="lg" />
                  <div>
                    <div className="font-display text-foreground">{client.name}</div>
                    <div className="text-xs text-muted-foreground">{client.blurb}</div>
                  </div>
                </div>
                <ClientPanel client={client} info={info} />
              </div>
            </div>
          </div>
        </>
      )}

      {/* Connected apps */}
      <div className="bg-card rounded-lg border border-border p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div className="text-xs font-display uppercase tracking-wider text-muted-foreground">Connected apps</div>
          <span className="text-xs text-muted-foreground">{apps.length} signed in</span>
        </div>
        {apps.length === 0 ? (
          <div className="text-sm text-muted-foreground flex items-center gap-2 py-2"><Bot className="w-4 h-4" /> No AI apps signed in yet. Apps you sign in to appear here.</div>
        ) : (
          <ul className="divide-y divide-border">
            {apps.map(a => (
              <li key={a.id} className="py-3 flex items-center gap-3">
                <div className="h-8 w-8 rounded-md bg-secondary flex items-center justify-center shrink-0">
                  <Plug className="w-4 h-4 text-muted-foreground" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="text-sm text-foreground truncate">
                    {a.name}
                    {a.verified_host && <span className="ml-1.5 text-[11px] text-success-foreground" title="The app proved it's served from this domain">✓ {a.verified_host}</span>}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    Signed in {relTime(a.created_at)} · used {relTime(a.last_used_at)}
                    {connectionExpiry(a.expires_at) && (
                      <span className={connectionExpiry(a.expires_at)!.warn ? "text-warning-foreground font-medium" : ""}>
                        {" · "}{connectionExpiry(a.expires_at)!.text}
                      </span>
                    )}
                  </div>
                </div>
                <button onClick={() => setRevoke(a)}
                        className="h-8 px-3 rounded-md text-xs text-muted-foreground hover:text-destructive hover:bg-destructive/10 flex items-center gap-1.5">
                  <Unplug className="w-3.5 h-3.5" /> Disconnect
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="text-xs text-muted-foreground flex items-center gap-1.5 pt-1">
          <KeyRound className="w-3.5 h-3.5" />
          Apps using an API key aren't listed here: {info.api_keys} key{info.api_keys === 1 ? "" : "s"} in <Link to={API_KEYS_PATH} className="text-primary">Settings → Security</Link>.
        </p>
      </div>

      <ConfirmDialog
        open={revoke !== null}
        title={`Disconnect ${revoke?.name}?`}
        message="It stops working immediately. You can connect it again later."
        confirmLabel="Disconnect"
        busy={revoking}
        onConfirm={doRevoke}
        onCancel={() => setRevoke(null)}
      />
    </div>
  );
}
