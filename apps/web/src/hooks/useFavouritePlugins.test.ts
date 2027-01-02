import { describe, expect, it } from "vitest";
import { withFavourite } from "./useFavouritePlugins";

describe("withFavourite", () => {
  it("adds a plugin", () => {
    expect(withFavourite(["a"], "b", true)).toEqual(["a", "b"]);
  });

  it("does not duplicate a plugin that is already starred", () => {
    expect(withFavourite(["a", "b"], "b", true)).toEqual(["a", "b"]);
  });

  it("removes a plugin and leaves the others in order", () => {
    expect(withFavourite(["a", "b", "c"], "b", false)).toEqual(["a", "c"]);
  });

  it("removing a plugin that is not starred changes nothing", () => {
    expect(withFavourite(["a"], "z", false)).toEqual(["a"]);
  });

  it("does not modify the list it was given", () => {
    const list = ["a"];
    withFavourite(list, "b", true);
    expect(list).toEqual(["a"]);
  });
});

// ── toggleFavouritePlugin ─────────────────────────────────────────────

import { QueryClient } from "@tanstack/react-query";
import { beforeEach, vi } from "vitest";
import { FAVOURITE_PLUGINS_KEY, toggleFavouritePlugin } from "./useFavouritePlugins";

const api = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock("@/lib/api", () => api);

const ok = () => Promise.resolve({ ok: true, status: 200 } as Response);
const fail = () => Promise.resolve({ ok: false, status: 500 } as Response);
const list = (qc: QueryClient) =>
  qc.getQueryData<{ plugins: string[] }>(FAVOURITE_PLUGINS_KEY)?.plugins;

describe("toggleFavouritePlugin", () => {
  let qc: QueryClient;
  beforeEach(() => {
    qc = new QueryClient();
    api.apiFetch.mockReset();
  });

  it("stars with PUT, then un-stars the same plugin with DELETE", async () => {
    qc.setQueryData(FAVOURITE_PLUGINS_KEY, { plugins: [] });
    api.apiFetch.mockImplementation(ok);

    await toggleFavouritePlugin(qc, "p1");
    expect(api.apiFetch).toHaveBeenLastCalledWith("/api/favourites/plugins/p1", { method: "PUT" });
    expect(list(qc)).toEqual(["p1"]);

    await toggleFavouritePlugin(qc, "p1");
    expect(api.apiFetch).toHaveBeenLastCalledWith("/api/favourites/plugins/p1", { method: "DELETE" });
    expect(list(qc)).toEqual([]);
  });

  it("rolls a failed star back even when the list never loaded", async () => {
    // Regression: with no cached list, the rollback wrote `undefined`, which
    // TanStack ignores, so the star stayed on and could not be cleared.
    api.apiFetch.mockImplementation(fail);
    await toggleFavouritePlugin(qc, "p1");
    expect(list(qc)).toEqual([]);
  });

  it("keeps a star on when the server refuses to remove it", async () => {
    qc.setQueryData(FAVOURITE_PLUGINS_KEY, { plugins: ["p1", "p2"] });
    api.apiFetch.mockImplementation(fail);
    await toggleFavouritePlugin(qc, "p1");
    expect(list(qc)).toEqual(["p1", "p2"]);
  });

  it("rolls back when the request itself throws", async () => {
    qc.setQueryData(FAVOURITE_PLUGINS_KEY, { plugins: [] });
    api.apiFetch.mockRejectedValue(new Error("offline"));
    await toggleFavouritePlugin(qc, "p1");
    expect(list(qc)).toEqual([]);
  });
});
