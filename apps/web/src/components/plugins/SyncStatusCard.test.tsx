/**
 * SyncStatusCard is rendered before the plugin manifest is known, so
 * `isUtility` starts false and flips to true for utility plugins (Webhooks,
 * ClickHouse, MySQL, ML Runtime). Every hook must run on every render, or
 * React throws "Rendered fewer hooks than expected" and the whole Settings
 * tab is replaced by the error screen.
 */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({
    user: { id: "u1", email: "admin@example.com" },
    loading: false,
    hasPermission: () => true,
  }),
}));

vi.mock("@/lib/api", () => ({
  apiFetch: async () => ({
    ok: true,
    status: 200,
    statusText: "OK",
    json: async () => ({}),
  }),
}));

vi.mock("@/lib/background-jobs", async (importOriginal) => {
  const real = await importOriginal<typeof import("@/lib/background-jobs")>();
  return { ...real, fetchBackgroundStatus: async () => null };
});

import SyncStatusCard from "./SyncStatusCard";

let host: HTMLDivElement;
let root: Root;

async function render(isUtility: boolean) {
  await act(async () => {
    root.render(<SyncStatusCard pluginId="webhooks" isUtility={isUtility} />);
  });
  await act(async () => {
    await Promise.resolve();
  });
}

beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  vi.spyOn(console, "error").mockImplementation(() => {});
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.restoreAllMocks();
});

describe("SyncStatusCard", () => {
  it("renders nothing for a utility plugin", async () => {
    await render(true);
    expect(host.innerHTML).toBe("");
  });

  it("does not throw when isUtility flips from false to true after the manifest loads", async () => {
    await render(false);
    await expect(render(true)).resolves.toBeUndefined();
    expect(host.innerHTML).toBe("");
  });

  it("does not throw when isUtility flips back to false", async () => {
    await render(true);
    await expect(render(false)).resolves.toBeUndefined();
  });
});
