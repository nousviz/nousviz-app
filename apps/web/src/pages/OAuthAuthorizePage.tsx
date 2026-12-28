/**
 * B358: the consent screen an AI app opens when it signs in to NousViz
 * (/oauth/authorize?client_id=…&redirect_uri=…&code_challenge=…).
 *
 * AuthGate shows the sign-in form first if needed, keeping this URL. The
 * page asks the API to validate the request, shows who is asking and what
 * it may read, and sends the browser back to the app with a one-time code
 * (Allow) or access_denied (Deny). Requests with a bad client or redirect
 * address are shown as errors and never redirected.
 */
import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Check, CheckCircle2, Loader2, Lock, ShieldCheck, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { consentBrand } from "@/lib/ai-clients";
import { cn } from "@/lib/utils";
import { ClientMark } from "@/components/ai/ClientMark";
import { useMarkBootReadyOnMount } from "@/components/layout/BootCoordinator";

interface Consent {
  client: { name: string; kind: string; verified_host?: string | null };
  redirect_host: string;
  scopes: string[];
  user: { name?: string | null; email: string; role: string };
  ai_access: boolean;
  plugins: { id: string; name: string }[];
  connections: { id: string; name: string; engine: string }[];
  dashboards?: boolean;
}

type ErrorDetail = { error?: string; error_description?: string; redirect_to?: string };

export default function OAuthAuthorizePage() {
  useMarkBootReadyOnMount();
  const params = useMemo(() => Object.fromEntries(new URLSearchParams(window.location.search)), []);
  const [consent, setConsent] = useState<Consent | null>(null);
  const [error, setError] = useState<ErrorDetail | null>(null);
  const [busy, setBusy] = useState<"allow" | "deny" | null>(null);
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    (async () => {
      const res = await apiFetch(`/api/ai/oauth/authorize${window.location.search}`);
      const data = await res.json().catch(() => null);
      if (!res.ok) {
        const d = data?.detail;
        setError(typeof d === "object" && d ? d : { error_description: typeof d === "string" ? d : "This sign-in request isn't valid." });
        return;
      }
      setConsent(data);
    })();
  }, []);

  const go = (url: string) => {
    setLeaving(true);
    window.location.assign(url);
  };

  const decide = async (decision: "allow" | "deny") => {
    setBusy(decision);
    const res = await apiFetch("/api/ai/oauth/authorize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ params, decision }),
    });
    const data = await res.json().catch(() => null);
    setBusy(null);
    if (!res.ok) {
      const d = data?.detail;
      setError(typeof d === "object" && d ? d : { error_description: typeof d === "string" ? d : "Something went wrong." });
      return;
    }
    go(data.redirect_to);
  };

  return (
    <div className="min-h-screen bg-background flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-card border border-border rounded-xl shadow-xl p-6 space-y-5">
        {consent && !error ? (
          <ConnectionGraphic
            client={{ id: consentBrand(consent.client), name: consent.client.name }}
            state={leaving ? "connected" : busy === "allow" ? "connecting" : "waiting"}
          />
        ) : (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Sparkles className="w-4 h-4 text-primary" /> NousViz
          </div>
        )}

        {leaving && (
          <div className="flex items-center justify-center gap-2 text-sm text-foreground text-center"><CheckCircle2 className="w-4 h-4 text-success-foreground shrink-0" /> Connected. Returning to {consent?.client.name ?? "the app"}… You can close this tab if it doesn't move on.</div>
        )}

        {!leaving && error && (
          <div className="space-y-3">
            <div className="flex items-start gap-2">
              <AlertTriangle className="w-5 h-5 text-danger-foreground shrink-0 mt-0.5" />
              <div>
                <h1 className="text-base font-display text-foreground">This sign-in can't continue</h1>
                <p role="alert" className="text-sm text-muted-foreground mt-1">{error.error_description || error.error}</p>
              </div>
            </div>
            {error.redirect_to && (
              <button onClick={() => go(error.redirect_to!)} className="w-full h-10 rounded-md bg-secondary text-sm text-foreground hover:bg-secondary/80">
                Return to the app
              </button>
            )}
          </div>
        )}

        {!leaving && !error && !consent && (
          <div className="flex items-center gap-2 text-sm text-muted-foreground"><Loader2 className="w-4 h-4 animate-spin" /> Checking the request…</div>
        )}

        {!leaving && !error && consent && (
          <>
            <div className="text-center">
              <h1 className="text-lg font-display text-foreground">
                <span className="text-primary">{consent.client.name}</span> wants to use NousViz as you
              </h1>
              <p className="text-xs text-muted-foreground mt-1">
                Signed in as {consent.user.name || consent.user.email} ({consent.user.email})
              </p>
              <p className="text-xs text-muted-foreground mt-1 flex items-center justify-center gap-1">
                {consent.client.verified_host
                  ? <><ShieldCheck className="w-3 h-3 text-success-foreground" /> Verified as served from {consent.client.verified_host}</>
                  : <>Unverified app name. It will return to {consent.redirect_host}</>}
              </p>
            </div>

            {!consent.ai_access ? (
              <div className="rounded-md border border-amber-500/30 bg-amber-500/5 p-3 text-sm text-muted-foreground flex items-start gap-2">
                <Lock className="w-4 h-4 text-warning-foreground shrink-0 mt-0.5" />
                You don't have AI access. A superadmin can turn it on for you in System → Users.
              </div>
            ) : (
              <div className="space-y-3">
                <div className="text-sm text-foreground">
                  {consent.dashboards
                    ? <>It will be able to <b>read</b> the data below and <b>create dashboards</b> for you. It can't change or delete anything else.</>
                    : <>It will be able to <b>read</b>, never change:</>}
                </div>
                {consent.plugins.length === 0 && consent.connections.length === 0 ? (
                  <p className="text-sm text-muted-foreground">Nothing is picked for your AI yet. The app can connect, but will see no data until a superadmin picks plugins for you.</p>
                ) : (
                  <div className="flex flex-wrap gap-1.5 max-h-48 overflow-y-auto">
                    {consent.plugins.map(p => <span key={p.id} className="text-xs px-2 py-1 rounded-md bg-secondary text-foreground">{p.name}</span>)}
                    {consent.connections.map(c => <span key={c.id} className="text-xs px-2 py-1 rounded-md bg-blue-500/10 text-info-foreground">{c.name} · {c.engine}</span>)}
                  </div>
                )}
                <p className="text-xs text-muted-foreground">These are the plugins and connections picked for your AI, and no more than you can see yourself. You can disconnect the app any time in Settings → AI integrations.</p>
              </div>
            )}

            <div className="flex gap-2 pt-1">
              <button onClick={() => decide("deny")} disabled={busy !== null}
                      className="flex-1 h-10 rounded-md bg-secondary text-sm text-foreground hover:bg-secondary/80 disabled:opacity-50">
                {busy === "deny" ? "…" : "Deny"}
              </button>
              <button onClick={() => decide("allow")}
                      disabled={busy !== null || !consent.ai_access}
                      className="flex-1 h-10 rounded-md bg-primary text-primary-foreground text-sm hover:bg-primary/90 disabled:opacity-50 flex items-center justify-center gap-1.5">
                {busy === "allow" && <Loader2 className="w-4 h-4 animate-spin" />} Allow
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

/** The app's logo and NousViz's, linked: dots while it asks, moving dots
 *  while Allow is sent, a check once connected. */
function ConnectionGraphic({ client, state }: {
  client: { id: string; name: string };
  state: "waiting" | "connecting" | "connected";
}) {
  const line = cn("h-px flex-1 transition-colors duration-500", state === "connected" ? "bg-emerald-500/60" : "bg-border");
  return (
    <div className="flex items-center justify-center gap-3 pt-2" aria-label={`${client.name} connecting to NousViz`}>
      <ClientMark client={client} size="xl" />
      <div className="flex items-center gap-2 w-28" aria-hidden>
        <div className={line} />
        {state === "connected" ? (
          <span className="h-6 w-6 rounded-full bg-emerald-500/15 text-emerald-500 flex items-center justify-center">
            <Check className="w-3.5 h-3.5" />
          </span>
        ) : (
          <span className="flex items-center gap-1">
            {[0, 1, 2].map((i) => (
              <span key={i}
                    className={cn("h-1.5 w-1.5 rounded-full",
                      state === "connecting" ? "bg-primary animate-bounce" : "bg-muted-foreground/60 animate-pulse")}
                    style={{ animationDelay: `${i * 180}ms` }} />
            ))}
          </span>
        )}
        <div className={line} />
      </div>
      <div className="h-14 w-14 rounded-2xl bg-primary flex items-center justify-center shrink-0 shadow-sm">
        <img src="/nousviz-icon.svg" alt="NousViz" className="h-7 w-7" />
      </div>
    </div>
  );
}
