/**
 * Opening a table in the Data Explorer shows a loading skeleton while the
 * first page of rows is fetched. The skeleton's React keys used
 * `Database.name.length`, but lucide icons are objects with no `name`, so the
 * first render threw "Cannot read properties of undefined (reading 'length')"
 * and every table page crashed.
 */
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/components/layout/BootCoordinator", () => ({
  useMarkBootReadyOnMount: () => {},
}));

const META = {
  name: "deals",
  schema: "affiliate_demo",
  connection_id: "c1",
  table_type: "BASE TABLE",
  row_count_estimate: 3,
  columns: [{ name: "id", data_type: "integer", is_nullable: false, ordinal_position: 1 }],
};

vi.mock("@/lib/api", () => ({
  apiFetch: (url: string) => {
    if (url.includes("/rows")) return new Promise(() => {}); // rows never arrive: keep the skeleton up
    return Promise.resolve({ ok: true, status: 200, json: async () => META, text: async () => "" });
  },
}));

import ConnectionTableRowsPage from "./ConnectionTableRowsPage";

let host: HTMLDivElement;
let root: Root;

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

describe("ConnectionTableRowsPage", () => {
  it("shows the loading skeleton while the first rows load, without throwing", async () => {
    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/connections/c1/tables/affiliate_demo/deals"]}>
          <Routes>
            <Route path="/connections/:id/tables/:schema/:table" element={<ConnectionTableRowsPage />} />
          </Routes>
        </MemoryRouter>,
      );
    });
    // Let the metadata request resolve so the rows request (and skeleton) start.
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(host.querySelectorAll(".animate-pulse").length).toBe(8);
  });
});
