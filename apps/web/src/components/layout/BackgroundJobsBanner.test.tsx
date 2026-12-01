/**
 * B350 (v1.2.0): the banner shown while background jobs are not running.
 *
 * Rendered into jsdom with react-dom; the current user and the status
 * request are replaced.
 */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BackgroundStatus } from "@/lib/background-jobs";

const session = vi.hoisted(() => ({
  user: { id: "u1", email: "someone@example.com" } as { id: string; email: string } | null,
  loading: false,
  permissions: new Set<string>(),
  status: null as unknown,
  fetches: 0,
}));

vi.mock("@/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({
    user: session.user,
    loading: session.loading,
    hasPermission: (p: string) => session.permissions.has(p),
  }),
}));

vi.mock("@/lib/background-jobs", async (importOriginal) => {
  const real = await importOriginal<typeof import("@/lib/background-jobs")>();
  return {
    ...real,
    fetchBackgroundStatus: async () => {
      session.fetches += 1;
      return session.status as BackgroundStatus | null;
    },
  };
});

import BackgroundJobsBanner from "./BackgroundJobsBanner";

const DOWN: BackgroundStatus = {
  ok: false,
  known: true,
  scheduler_alive: false,
  worker_alive: false,
  alerts_alive: false,
  down: ["scheduler", "jobs-worker"],
  not_reporting: [],
  stopped_at: "2026-11-27T15:27:00+00:00",
  stopped_for_seconds: 3 * 86400 + 7 * 3600,
  queued: 2,
  oldest_queued_seconds: 1800,
  checked_at: "2026-11-30T22:14:00+00:00",
};

let host: HTMLDivElement;
let root: Root;

async function render() {
  await act(async () => {
    root.render(
      <MemoryRouter>
        <BackgroundJobsBanner />
      </MemoryRouter>,
    );
  });
  // Let the status request resolve and the state settle.
  await act(async () => {
    await Promise.resolve();
  });
}

const banner = () => host.querySelector('[data-testid="background-jobs-banner"]');

beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  sessionStorage.clear();
  session.user = { id: "u1", email: "someone@example.com" };
  session.loading = false;
  session.permissions = new Set();
  session.status = DOWN;
  session.fetches = 0;
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
});

describe("BackgroundJobsBanner", () => {
  it("gives an administrator the two commands and the docs link", async () => {
    session.permissions = new Set(["system.admin"]);
    await render();
    const text = banner()?.textContent ?? "";
    expect(text).toContain("Background jobs are not running, so nothing is syncing and no alerts are sent.");
    expect(text).toContain("Last seen:");
    expect(text).toContain("pm2 status");
    expect(text).toContain("pm2 resurrect");
    expect(banner()?.querySelector("a")?.getAttribute("href")).toBe("/docs/getting-started");
  });

  it("gives everyone else the short wording, with no commands", async () => {
    await render();
    const text = banner()?.textContent ?? "";
    expect(text).toContain(
      "Data is not updating. Background jobs stopped 3 days ago. Please tell your administrator.",
    );
    expect(text).not.toContain("pm2");
    expect(text).not.toContain("jobs-worker");
    expect(banner()?.querySelector("a")).toBeNull();
  });

  it("names the alert runner only when that is all that stopped", async () => {
    session.status = {
      ...DOWN, ok: true, down: [], scheduler_alive: true, worker_alive: true,
      alerts_down: true, alerts_stopped_at: "2026-11-30T15:00:00+00:00", alerts_stopped_for_seconds: 3 * 3600,
    };
    session.permissions = new Set(["system.admin"]);
    await render();
    let text = banner()?.textContent ?? "";
    expect(text).toContain("The alert runner is not running, so no alerts are sent. Syncs are not affected.");
    expect(text).toContain("If alerts is missing, run pm2 resurrect");
    expect(text).not.toContain("jobs-worker");

    session.permissions = new Set();
    await render();
    text = banner()?.textContent ?? "";
    expect(text).toContain("Alerts are not being sent. The alert runner stopped 3 hours ago. Please tell your administrator.");
    expect(text).not.toContain("pm2");
  });

  it("shows nothing while everything is running", async () => {
    session.status = { ...DOWN, ok: true, down: [] };
    await render();
    expect(banner()).toBeNull();
  });

  it("shows nothing when the state is unknown", async () => {
    session.status = { ...DOWN, known: false };
    await render();
    expect(banner()).toBeNull();
    session.status = null; // the request failed
    await render();
    expect(banner()).toBeNull();
  });

  it("asks nothing and shows nothing when no one is signed in", async () => {
    session.user = null;
    await render();
    expect(banner()).toBeNull();
    expect(session.fetches).toBe(0);
  });

  it("can be dismissed for the session", async () => {
    await render();
    expect(banner()).not.toBeNull();
    await act(async () => {
      (banner()?.querySelector("button") as HTMLButtonElement).click();
    });
    expect(banner()).toBeNull();
    expect(sessionStorage.getItem("nousviz_background_jobs_dismissed")).toBe("1");
  });

  it("stays dismissed on the next page in the same session", async () => {
    sessionStorage.setItem("nousviz_background_jobs_dismissed", "1");
    await render();
    expect(banner()).toBeNull();
  });

  it("forgets the dismissal once the jobs are back, so the next outage shows", async () => {
    sessionStorage.setItem("nousviz_background_jobs_dismissed", "1");
    session.status = { ...DOWN, ok: true, down: [] };
    await render();
    expect(sessionStorage.getItem("nousviz_background_jobs_dismissed")).toBeNull();
  });
});
