/**
 * B350 (v1.2.0): the wording shown when background jobs are not running.
 */
import { describe, expect, it } from "vitest";
import {
  adminMessage,
  backgroundJobsDown,
  durationLabel,
  lastSeenLabel,
  userMessage,
  type BackgroundStatus,
} from "./background-jobs";

function status(over: Partial<BackgroundStatus> = {}): BackgroundStatus {
  return {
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
    ...over,
  };
}

describe("backgroundJobsDown", () => {
  it("is true only for a known outage", () => {
    expect(backgroundJobsDown(status())).toBe(true);
    expect(backgroundJobsDown(status({ ok: true, down: [] }))).toBe(false);
  });

  it("says nothing when the state is unknown", () => {
    expect(backgroundJobsDown(null)).toBe(false);
    // A database from before v1.2.0: no heartbeat table.
    expect(backgroundJobsDown(status({ known: false }))).toBe(false);
  });
});

describe("durationLabel", () => {
  it("uses the largest whole unit", () => {
    expect(durationLabel(3 * 86400 + 7 * 3600)).toBe("3 days");
    expect(durationLabel(86400)).toBe("1 day");
    expect(durationLabel(7 * 3600 + 59)).toBe("7 hours");
    expect(durationLabel(3600)).toBe("1 hour");
    expect(durationLabel(12 * 60)).toBe("12 minutes");
    expect(durationLabel(60)).toBe("1 minute");
  });

  it("does not say zero", () => {
    expect(durationLabel(59)).toBe("less than a minute");
    expect(durationLabel(null)).toBe("less than a minute");
    expect(durationLabel(undefined)).toBe("less than a minute");
  });
});

describe("the two wordings", () => {
  it("tells an administrator what stopped and since when", () => {
    const text = adminMessage(status());
    expect(text).toContain("Background jobs are not running");
    expect(text).toContain("nothing is syncing and no alerts are sent");
    expect(text).toContain("Last seen:");
    expect(text).not.toContain("unknown");
  });

  it("gives everyone else no commands and no server detail", () => {
    const text = userMessage(status());
    expect(text).toBe(
      "Data is not updating. Background jobs stopped 3 days ago. Please tell your administrator.",
    );
    for (const word of ["pm2", "scheduler", "jobs-worker", "resurrect", "server"]) {
      expect(text).not.toContain(word);
    }
  });
});

describe("lastSeenLabel", () => {
  it("falls back when there is no usable time", () => {
    expect(lastSeenLabel(null)).toBe("unknown");
    expect(lastSeenLabel("not a date")).toBe("unknown");
    expect(lastSeenLabel("2026-11-27T15:27:00+00:00")).not.toBe("unknown");
  });
});
