/**
 * The uninstall dialog when the server refuses or fails. Before, a 403
 * from /uninstall-check was read as the impact summary and the dialog
 * crashed; a refused DELETE closed it without a word.
 */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const server = vi.hoisted(() => ({
  responses: {} as Record<string, { status: number; body: unknown }>,
  calls: [] as string[],
}));

vi.mock("@/lib/api", () => ({
  apiFetch: async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    server.calls.push(key);
    const r = server.responses[key];
    if (!r) throw new TypeError("Failed to fetch");
    return new Response(JSON.stringify(r.body), { status: r.status, headers: { "Content-Type": "application/json" } });
  },
}));

import UninstallPluginModal from "./UninstallPluginModal";
import { MANAGE_PLUGINS_HINT, pluginActionError } from "@/hooks/useCanManagePlugins";

const DENIED = { detail: "Permission denied: this action requires plugins.install." };
const CHECK = {
  plugin_id: "hubspot-analytics", display_name: "HubSpot", dependents: [], references: [], tables: [],
  data_dirs: [], has_dependents: false, has_references: false, has_data: false,
};

let host: HTMLDivElement;
let root: Root;
const onClose = vi.fn();
const onComplete = vi.fn();

async function settle() {
  for (let i = 0; i < 5; i++) await act(async () => { await new Promise(r => setTimeout(r, 0)); });
}

async function render() {
  await act(async () => {
    root.render(<UninstallPluginModal pluginId="hubspot-analytics" pluginName="HubSpot" onClose={onClose} onComplete={onComplete} />);
  });
  await settle();
}

const text = () => host.textContent ?? "";
const button = (label: string) =>
  [...host.querySelectorAll("button")].find(b => b.textContent?.trim().startsWith(label)) as HTMLButtonElement | undefined;

beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  server.responses = {};
  server.calls = [];
  onClose.mockReset();
  onComplete.mockReset();
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
});

describe("UninstallPluginModal", () => {
  it("says permission denied when the impact check is refused, without crashing", async () => {
    server.responses["GET /api/plugins/hubspot-analytics/uninstall-check"] = { status: 403, body: DENIED };
    await render();
    expect(text()).toContain("Can't uninstall HubSpot");
    expect(host.querySelector('[role="alert"]')?.textContent).toContain(DENIED.detail);
    expect(button("Uninstall")).toBeUndefined();
    await act(async () => { button("Close")!.click(); });
    expect(onClose).toHaveBeenCalled();
  });

  it("shows a refused uninstall instead of closing silently", async () => {
    server.responses["GET /api/plugins/hubspot-analytics/uninstall-check"] = { status: 200, body: CHECK };
    server.responses["DELETE /api/plugins/hubspot-analytics/install"] = { status: 403, body: DENIED };
    await render();
    expect(text()).toContain("Uninstall HubSpot?");
    await act(async () => { button("Uninstall HubSpot")!.click(); });
    await settle();
    expect(host.querySelector('[role="alert"]')?.textContent).toContain(DENIED.detail);
    expect(onClose).not.toHaveBeenCalled();
    expect(onComplete).not.toHaveBeenCalled();
  });

  it("still uninstalls when allowed", async () => {
    server.responses["GET /api/plugins/hubspot-analytics/uninstall-check"] = { status: 200, body: CHECK };
    server.responses["DELETE /api/plugins/hubspot-analytics/install"] = {
      status: 200, body: { status: "uninstalled", uninstalled: ["hubspot-analytics"], restart_required: false },
    };
    await render();
    await act(async () => { button("Uninstall HubSpot")!.click(); });
    await settle();
    expect(text()).toContain("hubspot-analytics uninstalled");
    expect(onComplete).toHaveBeenCalledWith(["hubspot-analytics"]);
  });
});

describe("pluginActionError", () => {
  it("prefers the server's message, then explains a 403, then the fallback", () => {
    expect(pluginActionError(403, DENIED, "x")).toBe(DENIED.detail);
    expect(pluginActionError(403, null, "x")).toBe(MANAGE_PLUGINS_HINT);
    expect(pluginActionError(500, { detail: { error: "obj" } }, "Install failed")).toBe("Install failed");
  });
});
