import { useState, useEffect } from "react";
import { useLocation } from "react-router-dom";
import { Share2, Link2, Lock, Check, X, Copy, Clock, Trash2, Plus, ChevronDown, ChevronUp } from "lucide-react";
import { cn } from "@/lib/utils";
import { apiFetch } from "@/lib/api";
import { buttonVariants } from "@/components/ui/Button";
import { Tooltip } from "@/components/ui/Tooltip";
import { inputVariants } from "@/components/ui/Input";
import { useConfirm } from "@/components/ui/ConfirmProvider";
import { useToast } from "@/components/ui/Toast";
import { apiErrorMessage } from "@/lib/apiError";

interface ExistingShare {
  share_id: string;
  title: string;
  page_path: string;
  notes?: string;
  has_password: boolean;
  expires_at: string;
  access_count: number;
  expired: boolean;
  revoked: boolean;
}

interface AccessLogEntry {
  accessed_at: string;
  ip_address: string | null;
  user_agent: string | null;
  success: boolean;
}

export default function ShareButton() {
  const confirm = useConfirm();
  const toast = useToast();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState<"loading" | "existing" | "create" | "result">("loading");
  const [existing, setExisting] = useState<ExistingShare[]>([]);
  const [expandedShare, setExpandedShare] = useState<string | null>(null);
  const [accessLog, setAccessLog] = useState<AccessLogEntry[]>([]);
  const [editTitle, setEditTitle] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [password, setPassword] = useState("");
  const [usePassword, setUsePassword] = useState(false);
  const [expireHours, setExpireHours] = useState(168);
  const [result, setResult] = useState<{ url: string; share_id: string; has_password: boolean } | null>(null);
  const [copied, setCopied] = useState(false);
  const [creating, setCreating] = useState(false);

  // Only show on plugin dashboard tabs (not overview/settings/alerts)
  const isPlugin = /^\/plugin\/[^/]+\/[^/]+$/.test(location.pathname);
  const excluded = ["/settings", "/alerts", "/overview"];
  const isShareable = isPlugin && !excluded.some(e => location.pathname.endsWith(e));

  // Load existing shares on mount + when page changes (for badge indicator)
  useEffect(() => {
    if (!isShareable) return;
    apiFetch("/api/shares")
      .then(r => r.json())
      .then(data => {
        const active = (data.links || []).filter(
          (l: ExistingShare) => l.page_path === location.pathname && !l.expired && !l.revoked
        );
        setExisting(active);
      })
      .catch(() => {});
  }, [location.pathname, isShareable]);

  // Set mode when dropdown opens
  useEffect(() => {
    if (!open) return;
    setMode(existing.length > 0 ? "existing" : "create");
  }, [open, existing.length]);

  const handleCreate = async () => {
    setCreating(true);
    try {
      const res = await apiFetch("/api/shares", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          page_path: location.pathname,
          title: document.title,
          resource_type: "plugin_dashboard",
          filters: {},
          password: usePassword && password ? password : null,
          expires_hours: expireHours,
        }),
      });
      const data = await res.json();
      setResult(data);
      setMode("result");
    } finally {
      setCreating(false);
    }
  };

  const handleExpand = async (share: ExistingShare) => {
    if (expandedShare === share.share_id) { setExpandedShare(null); return; }
    setExpandedShare(share.share_id);
    setEditTitle(share.title);
    setEditNotes(share.notes || "");
    // Load access log
    try {
      const res = await apiFetch(`/api/shares/${share.share_id}/log`);
      const data = await res.json();
      setAccessLog(data.log || []);
    } catch { setAccessLog([]); }
  };

  const handleSaveEdit = async (shareId: string) => {
    setSaving(true);
    try {
      await apiFetch(`/api/shares/${shareId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: editTitle, notes: editNotes }),
      });
      setExisting(prev => prev.map(s => s.share_id === shareId ? { ...s, title: editTitle, notes: editNotes } : s));
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } finally { setSaving(false); }
  };

  const handleRevoke = async (shareId: string, accessCount: number) => {
    const viewed = accessCount > 0
      ? `It has been viewed ${accessCount} time${accessCount !== 1 ? "s" : ""}. `
      : "";
    if (!(await confirm({
      title: "Revoke this link?",
      message: `${viewed}Anyone who has it loses access immediately.`,
      confirmLabel: "Revoke",
    }))) return;
    const res = await apiFetch(`/api/shares/${shareId}`, { method: "DELETE" });
    if (!res.ok) { toast.error("Couldn't revoke the link", await apiErrorMessage(res)); return; }
    toast.success("Link revoked");
    setExisting(prev => prev.filter(s => s.share_id !== shareId));
    if (existing.length <= 1) setMode("create");
  };

  const handleCopy = (url: string) => {
    const fullUrl = `${window.location.origin}${url}`;
    navigator.clipboard.writeText(fullUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleClose = () => {
    setOpen(false);
    setResult(null);
    setPassword("");
    setUsePassword(false);
    setCopied(false);
  };

  // Always render for consistent topbar layout — disabled when not shareable
  if (!isShareable) {
    return (
      <Tooltip label="Sharing works on plugin pages">
        <button
          disabled
          aria-label="Share (works on plugin pages)"
          className="h-9 w-9 rounded-md bg-secondary flex items-center justify-center text-muted-foreground/30 cursor-not-allowed"
        >
          <Share2 className="h-4 w-4" />
        </button>
      </Tooltip>
    );
  }

  const shareLabel = existing.length > 0
    ? `Share this page (${existing.length} active link${existing.length !== 1 ? "s" : ""})`
    : "Share this page";

  return (
    <div className="relative">
      <Tooltip label={shareLabel} hidden={open}>
        <button
          onClick={() => setOpen(!open)}
          aria-label={shareLabel}
          aria-expanded={open}
          className="h-9 w-9 rounded-md bg-secondary hover:bg-secondary/80 flex items-center justify-center text-muted-foreground hover:text-foreground transition-colors"
        >
          <Share2 className="h-4 w-4" />
        </button>
      </Tooltip>
      {/* Active shares indicator dot */}
      {existing.length > 0 && (
        <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-info border-2 border-background" />
      )}

      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={handleClose} />
          <div className="absolute right-0 top-11 z-50 w-[340px] bg-card border border-border rounded-lg shadow-xl p-4">

            {/* Loading */}
            {mode === "loading" && (
              <div className="py-4 text-center text-xs text-muted-foreground">Checking existing shares…</div>
            )}

            {/* Existing shares */}
            {mode === "existing" && (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-sm text-foreground flex items-center gap-2">
                    <Link2 className="w-4 h-4 text-primary" />
                    Active Links
                  </h3>
                  <button onClick={handleClose} className="text-muted-foreground hover:text-foreground">
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="space-y-2 max-h-[400px] overflow-y-auto">
                  {existing.map(share => (
                    <div key={share.share_id} className="rounded-md border border-border p-2.5 space-y-2">
                      <button
                        onClick={() => handleExpand(share)}
                        className="w-full flex items-center justify-between text-xs hover:text-foreground transition-colors py-0.5"
                      >
                        <div className="flex items-center gap-1.5">
                          {share.has_password && <span title="Password protected — cannot be recovered"><Lock className="w-3 h-3 text-warning-foreground" /></span>}
                          <span className="text-muted-foreground">
                            {share.access_count} view{share.access_count !== 1 ? "s" : ""}
                          </span>
                          <span className="text-muted-foreground">·</span>
                          <span className="text-muted-foreground">
                            expires {new Date(share.expires_at).toLocaleDateString()}
                          </span>
                        </div>
                        {expandedShare === share.share_id
                          ? <ChevronUp className="w-3 h-3 text-muted-foreground" />
                          : <ChevronDown className="w-3 h-3 text-muted-foreground" />
                        }
                      </button>
                      <div className="flex items-center gap-1.5">
                        <input
                          type="text"
                          readOnly
                          value={`${window.location.origin}/shared/${share.share_id}`}
                          className={cn(inputVariants({ size: "xs" }), "flex-1 font-mono-deck")}
                        />
                        <button
                          onClick={() => handleCopy(`/shared/${share.share_id}`)}
                          className={cn(
                            "h-7 px-2 rounded-md text-[11px] flex items-center gap-1 transition-colors",
                            copied ? "bg-success/15 text-success-foreground" : "bg-secondary text-foreground hover:bg-secondary/80"
                          )}
                        >
                          <Copy className="w-3 h-3" />
                          {copied ? "Copied" : "Copy"}
                        </button>
                        <button
                          onClick={() => handleRevoke(share.share_id, share.access_count)}
                          className={buttonVariants({ variant: "danger", size: "icon" })}
                          title="Revoke this link"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>

                      {/* Expanded: edit + access log */}
                      {expandedShare === share.share_id && (
                        <div className="border-t border-border pt-2 space-y-2">
                          <input
                            type="text"
                            value={editTitle}
                            onChange={e => setEditTitle(e.target.value)}
                            placeholder="Title"
                            className={cn(inputVariants({ size: "xs" }), "w-full")}
                          />
                          <input
                            type="text"
                            value={editNotes}
                            onChange={e => setEditNotes(e.target.value)}
                            placeholder="Add a note (e.g. For Q2 board review)"
                            className={cn(inputVariants({ size: "xs" }), "w-full")}
                          />
                          <button
                            onClick={() => handleSaveEdit(share.share_id)}
                            disabled={saving || saved}
                            className={cn(
                              "h-7 px-3 rounded-md text-[11px] transition-colors disabled:opacity-70",
                              saved ? "bg-success/15 text-success-foreground" : "bg-primary text-primary-foreground hover:bg-primary/90"
                            )}
                          >
                            {saving ? "Saving…" : saved ? "Saved ✓" : "Save"}
                          </button>

                          {/* Access log */}
                          {accessLog.length > 0 && (
                            <div className="space-y-1 pt-1">
                              <p className="text-[11px] text-muted-foreground font-semibold uppercase tracking-wider">Recent access</p>
                              {accessLog.slice(0, 5).map((entry, i) => (
                                <div key={i} className="flex items-center justify-between text-[11px]">
                                  <span className={entry.success ? "text-success-foreground" : "text-danger-foreground"}>
                                    {entry.success ? "✓" : "✗"} {entry.ip_address || "unknown"}
                                  </span>
                                  <span className="text-muted-foreground">
                                    {new Date(entry.accessed_at).toLocaleString()}
                                  </span>
                                </div>
                              ))}
                            </div>
                          )}
                          {accessLog.length === 0 && (
                            <p className="text-[11px] text-muted-foreground">No access yet</p>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                <button
                  onClick={() => setMode("create")}
                  className={cn(buttonVariants({ variant: "secondary", size: "sm" }), "w-full")}
                >
                  <Plus className="w-3 h-3" /> Create new link
                </button>
              </div>
            )}

            {/* Create new share */}
            {mode === "create" && (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-sm text-foreground flex items-center gap-2">
                    <Link2 className="w-4 h-4 text-primary" />
                    Share Link
                  </h3>
                  <button onClick={handleClose} className="text-muted-foreground hover:text-foreground">
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                {existing.length > 0 && (
                  <button
                    onClick={() => setMode("existing")}
                    className="w-full text-[11px] text-primary hover:underline text-left"
                  >
                    ← Back to {existing.length} existing link{existing.length !== 1 ? "s" : ""}
                  </button>
                )}

                <p className="text-xs text-muted-foreground font-body">
                  Generate a shareable link to this dashboard. Anyone with the link can view it without logging in.
                </p>

                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={usePassword}
                    onChange={(e) => setUsePassword(e.target.checked)}
                    className="rounded-md"
                  />
                  <Lock className="w-3 h-3 text-muted-foreground" />
                  <span className="text-muted-foreground">Password protect</span>
                </label>

                {usePassword && (
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter password..."
                    className={cn(inputVariants({ size: "sm" }), "w-full")}
                  />
                )}

                <div className="flex items-center gap-2">
                  <Clock className="w-3 h-3 text-muted-foreground" />
                  <select
                    value={expireHours}
                    onChange={(e) => setExpireHours(Number(e.target.value))}
                    className={cn(inputVariants({ size: "sm" }), "flex-1")}
                  >
                    <option value={24}>Expires in 1 day</option>
                    <option value={168}>Expires in 7 days</option>
                    <option value={720}>Expires in 30 days</option>
                    <option value={8760}>Expires in 1 year</option>
                  </select>
                </div>

                <button
                  onClick={handleCreate}
                  disabled={creating || (usePassword && !password)}
                  className={cn(buttonVariants({ variant: "primary", size: "md" }), "w-full")}
                >
                  {creating ? "Creating..." : "Generate Link"}
                </button>
              </div>
            )}

            {/* Result */}
            {mode === "result" && result && (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-sm text-foreground flex items-center gap-2">
                    <Check className="w-4 h-4 text-success-foreground" />
                    Link Created
                  </h3>
                  <button onClick={handleClose} className="text-muted-foreground hover:text-foreground">
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    readOnly
                    value={`${window.location.origin}${result.url}`}
                    className={cn(inputVariants({ size: "sm" }), "flex-1 font-mono-deck")}
                  />
                  <button
                    onClick={() => handleCopy(result.url)}
                    className={cn(
                      "h-8 px-3 rounded-md text-xs flex items-center gap-1 transition-colors",
                      copied ? "bg-success/15 text-success-foreground" : "bg-secondary text-foreground hover:bg-secondary/80"
                    )}
                  >
                    <Copy className="w-3 h-3" />
                    {copied ? "Copied" : "Copy"}
                  </button>
                </div>

                {result.has_password && (
                  <p className="text-[11px] text-warning-foreground flex items-center gap-1">
                    <Lock className="w-2.5 h-2.5" />
                    Password required to access
                  </p>
                )}

                <p className="text-[11px] text-muted-foreground">
                  Anyone with this link can view the dashboard without logging in.
                </p>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
