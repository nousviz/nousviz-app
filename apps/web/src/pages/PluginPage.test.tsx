/**
 * A plugin's `frontend.settings_component` replaces the built-in credential
 * fields on its Settings tab; without it, untrusted, or when it isn't
 * registered, the built-in fields are shown.
 */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/components/layout/BootCoordinator", () => ({
  useBootCoordinator: () => ({ markBootPageReady: () => {} }),
}));
vi.mock("@/hooks/useCurrentUser", () => {
  const user = { hasPermission: () => true, loading: false };
  return { useCurrentUser: () => user };
});
vi.mock("@/components/plugins/SyncStatusCard", () => ({ default: () => <div>SYNC CARD</div> }));
vi.mock("@/widgets/DashboardRenderer", () => ({ default: () => <div>DASHBOARD</div> }));

let frontend: Record<string, unknown> | undefined;
const FIELD = { name: "api_key", label: "Built-in key", type: "password" };

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  apiFetch: async (url: string) => {
    const body = url.endsWith("/connections") ? { connections: [{ fields: [FIELD], values: {} }] }
      : url.endsWith("/settings") ? { settings: [] }
      : url.endsWith("/shares") ? { links: [] }
      : { display_name: "P", version: "1", dashboards: [], navigation: [], connections: [{ fields: [FIELD] }], frontend };
    return { ok: true, status: 200, json: async () => body, text: async () => "" };
  },
}));

import PluginPage from "./PluginPage";
import { notifyPluginLoaderCompleted, registerPluginComponent } from "@/widgets/plugin-components";

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  registerPluginComponent("MySettings", async () => ({ default: ({ pluginId }) => <div>MINE for {pluginId}</div> }));
  notifyPluginLoaderCompleted();
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
});

async function open() {
  await act(async () => {
    root.render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={["/plugin/p/settings"]}>
          <Routes><Route path="/plugin/:pluginId/*" element={<PluginPage />} /></Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
  });
  await vi.waitFor(async () => {
    await act(async () => { await new Promise((r) => setTimeout(r, 10)); });
    expect(host.textContent).toMatch(/MINE|Built-in key/);
  });
  return host.textContent ?? "";
}

const COMPONENTS = [{ name: "MySettings", path: "w.js" }];

describe("Settings tab", () => {
  it("shows the plugin's settings component, and keeps the rest of the tab", async () => {
    frontend = { components: COMPONENTS, trusted: true, settings_component: "MySettings" };
    const text = await open();
    expect(text).toContain("MINE for p");
    expect(text).not.toContain("Built-in key");
    expect(text).toContain("SYNC CARD");
  });

  it.each([
    ["no settings component", { components: COMPONENTS, trusted: true }],
    ["an untrusted plugin", { components: COMPONENTS, trusted: false, settings_component: "MySettings" }],
    ["a component that did not load", { components: COMPONENTS, trusted: true, settings_component: "Gone" }],
  ])("shows the built-in fields with %s", async (_name, fe) => {
    frontend = fe;
    const text = await open();
    expect(text).toContain("Built-in key");
    expect(text).not.toContain("MINE");
  });
});
