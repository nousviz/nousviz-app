import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import DatabaseCard, { type DatabaseStat } from "./DatabaseCard";

const base: DatabaseStat = { id: "1", name: "Main", engine: "newdb", engine_label: "NewDB", on_this_server: true, state: "ok", resources: {} };

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => { act(() => root.unmount()); host.remove(); });
const show = (db: DatabaseStat) => { act(() => root.render(<DatabaseCard db={db} />)); return host.textContent ?? ""; };

describe("DatabaseCard (P237)", () => {
  it("says a missing figure is not available, never zero", () => {
    const text = show(base);
    expect(text.match(/Not available/g)).toHaveLength(6);
    expect(text).not.toMatch(/\d/);
  });

  it("shows a real zero as zero, and figures against their limits", () => {
    const text = show({ ...base, on_this_server: false, resources: { memory_used_mb: 2048, memory_limit_mb: 4096, memory_errors: 0, queries_running: 0, queries_limit: 8,
      uptime_seconds: 172800, largest_tables: [{ name: "shop.orders", size_mb: 5, rows: 3000 }] } });
    for (const part of ["2.0 GB", "of 4.0 GB allowed", "0 times", "since it started, 2 days ago", "on another server", "of 8 at most"]) expect(text).toContain(part);
    expect(text).not.toContain("shop.orders");
    act(() => (host.querySelector("button") as HTMLButtonElement).click());
    expect(host.textContent).toContain("shop.orders");
    expect(host.textContent).toContain("3,000");
  });

  it("gives the reason when there are no figures", () => {
    const text = show({ ...base, state: "unreachable", reason: "The database can't be reached.", resources: null });
    expect(text).toContain("The database can't be reached.");
    expect(text).not.toContain("Not available");
  });

  const bar = (r: NonNullable<DatabaseStat["resources"]>) => {
    show({ ...base, resources: r });
    return host.querySelector('[aria-hidden="true"]')?.firstElementChild?.className ?? "";
  };

  it("colours memory green below 80%, amber from 80%, red from 95%", () => {
    expect(bar({ memory_used_mb: 700, memory_limit_mb: 1000 })).toContain("bg-emerald-500");
    expect(bar({ memory_used_mb: 800, memory_limit_mb: 1000 })).toContain("bg-amber-500");
    expect(bar({ memory_used_mb: 950, memory_limit_mb: 1000 })).toContain("bg-red-500");
  });

  it("colours disk by how full it is: amber from 85%, red from 95%", () => {
    expect(bar({ disk_total_gb: 100, disk_free_gb: 20 })).toContain("bg-emerald-500");
    expect(bar({ disk_total_gb: 100, disk_free_gb: 15 })).toContain("bg-amber-500");
    expect(bar({ disk_total_gb: 100, disk_free_gb: 5 })).toContain("bg-red-500");
  });

  it("shows no bar without a limit", () => {
    expect(bar({ memory_used_mb: 700 })).toBe("");
  });
});
