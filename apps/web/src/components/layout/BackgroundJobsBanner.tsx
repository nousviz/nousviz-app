/**
 * BackgroundJobsBanner — shown on every page while the scheduler or the
 * jobs worker is not running (B350, v1.2.0).
 *
 * Every signed-in user sees it, because anyone can be the first to notice
 * that data has stopped updating. Administrators get the steps to fix it;
 * everyone else is asked to tell an administrator, with no commands and
 * no server detail.
 *
 * Checked on load and every 5 minutes. The API answers from a 30-second
 * cache, so the cost does not grow with the number of open tabs.
 * Dismissing hides it for this browser session only.
 */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, X } from "lucide-react";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import {
  BACKGROUND_JOBS_DOC,
  adminMessage,
  backgroundJobsDown,
  fetchBackgroundStatus,
  userMessage,
  type BackgroundStatus,
} from "@/lib/background-jobs";

const DISMISS_KEY = "nousviz_background_jobs_dismissed";
const POLL_INTERVAL_MS = 5 * 60 * 1000;

function readDismissed(): boolean {
  try {
    return sessionStorage.getItem(DISMISS_KEY) === "1";
  } catch {
    return false;
  }
}

export default function BackgroundJobsBanner() {
  const { user, loading, hasPermission } = useCurrentUser();
  const [status, setStatus] = useState<BackgroundStatus | null>(null);
  const [dismissed, setDismissed] = useState<boolean>(readDismissed);

  const signedIn = !loading && !!user;

  useEffect(() => {
    if (!signedIn) return;
    let cancelled = false;
    const check = () => {
      fetchBackgroundStatus().then((s) => {
        if (cancelled) return;
        setStatus(s);
        // Once the jobs are back, a later outage must show again.
        if (s && s.known && s.ok) {
          try { sessionStorage.removeItem(DISMISS_KEY); } catch { /* storage unavailable */ }
          setDismissed(false);
        }
      });
    };
    check();
    const id = setInterval(check, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [signedIn]);

  const dismiss = useCallback(() => {
    try { sessionStorage.setItem(DISMISS_KEY, "1"); } catch { /* storage unavailable */ }
    setDismissed(true);
  }, []);

  if (!signedIn || dismissed || !status || !backgroundJobsDown(status)) return null;

  const isAdmin = hasPermission("system.admin");

  return (
    <div
      role="alert"
      data-testid="background-jobs-banner"
      className="bg-amber-500/10 border-b border-amber-500/20 px-4 py-2 text-sm text-warning-foreground flex items-start gap-2 shrink-0"
    >
      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
      <div className="flex-1 min-w-0">
        {isAdmin ? (
          <>
            <div>{adminMessage(status)}</div>
            <div className="text-xs mt-1">
              On the server, run <code className="font-mono">pm2 status</code>. If{" "}
              <code className="font-mono">scheduler</code> or{" "}
              <code className="font-mono">jobs-worker</code> is missing, run{" "}
              <code className="font-mono">pm2 resurrect</code>.{" "}
              <Link to={BACKGROUND_JOBS_DOC} className="underline hover:opacity-80">
                After a server restart
              </Link>
            </div>
          </>
        ) : (
          <div>{userMessage(status)}</div>
        )}
      </div>
      <button
        onClick={dismiss}
        className="ml-2 text-warning-foreground hover:opacity-80 transition-colors"
        title="Hide until you next sign in"
        aria-label="Dismiss"
      >
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}
