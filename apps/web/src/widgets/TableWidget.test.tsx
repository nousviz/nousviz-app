import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import TableWidget, { isHttpsUrl, linkDisplay } from "./TableWidget";

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => { act(() => root.unmount()); host.remove(); });

const render = (rows: Record<string, unknown>[]) => {
  act(() =>
    root.render(
      <TableWidget columns={[{ field: "v", label: "Value" }]} rows={rows} />,
    ),
  );
};

describe("TableWidget link cells (P238)", () => {
  it("accepts only https values as URLs", () => {
    expect(isHttpsUrl("https://nousviz.com/u/x/")).toBe(true);
    expect(isHttpsUrl(" https://nousviz.com ")).toBe(true);
    expect(isHttpsUrl("http://nousviz.com")).toBe(false);
    expect(isHttpsUrl("javascript:alert(1)")).toBe(false);
    expect(isHttpsUrl("plain text")).toBe(false);
    expect(isHttpsUrl(42)).toBe(false);
    expect(isHttpsUrl(null)).toBe(false);
  });

  it("strips scheme and trailing slash for display", () => {
    expect(linkDisplay("https://nousviz.com/u/x/")).toBe("nousviz.com/u/x");
    expect(linkDisplay("https://nousviz.com")).toBe("nousviz.com");
  });

  it("renders an https cell as a new-tab anchor", () => {
    render([{ v: "https://nousviz.com/u/x/" }]);
    const a = host.querySelector("a");
    expect(a).not.toBeNull();
    expect(a!.getAttribute("href")).toBe("https://nousviz.com/u/x/");
    expect(a!.getAttribute("target")).toBe("_blank");
    expect(a!.getAttribute("rel")).toBe("noopener noreferrer");
    expect(a!.textContent).toContain("nousviz.com/u/x");
  });

  it("renders non-https values as plain text, never anchors", () => {
    render([{ v: "javascript:alert(1)" }, { v: "http://a.b" }, { v: "hello" }, { v: 7 }]);
    expect(host.querySelector("a")).toBeNull();
    expect(host.textContent).toContain("javascript:alert(1)");
    expect(host.textContent).toContain("hello");
  });
});
