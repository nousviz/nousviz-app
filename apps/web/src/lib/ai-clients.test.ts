/**
 * B358: the AI integrations client catalog — install links, key variants, and
 * which apps can connect to which kind of server.
 */
import { describe, expect, it } from "vitest";
import {
  AI_CLIENTS, GROUPS, CHATGPT_APPS_URL, CLAUDE_CONNECTORS_URL, KEY_ENV_VAR, KEY_PLACEHOLDER, availability,
  consentBrand, cursorInstallLink, vscodeInstallLink, type Reachability,
} from "./ai-clients";
import { AI_CLIENT_ICONS } from "./ai-client-icons";

const URL_ = "https://nousviz.example.com/mcp";
const PUBLIC: Reachability = { https: true, host_kind: "public", cloud_apps: true, oauth: true };
const LAN: Reachability = { https: false, host_kind: "private", cloud_apps: false, oauth: false };
const LOCAL: Reachability = { https: false, host_kind: "localhost", cloud_apps: false, oauth: true };
const client = (id: string) => AI_CLIENTS.find(c => c.id === id)!;

describe("install links", () => {
  it("Cursor carries base64 JSON with the URL, and the key only in key mode", () => {
    const decode = (href: string) => JSON.parse(atob(decodeURIComponent(new URL(href).searchParams.get("config")!)));
    const signin = cursorInstallLink({ mcpUrl: URL_, mode: "signin" });
    expect(signin.startsWith("cursor://anysphere.cursor-deeplink/mcp/install?name=nousviz&config=")).toBe(true);
    expect(decode(signin)).toEqual({ url: URL_ });
    expect(decode(cursorInstallLink({ mcpUrl: URL_, mode: "key", key: "nv_abc" })))
      .toEqual({ url: URL_, headers: { Authorization: "Bearer nv_abc" } });
  });

  it("VS Code carries URL-encoded JSON of an http server", () => {
    const href = vscodeInstallLink({ mcpUrl: URL_, mode: "signin" });
    expect(href.startsWith("vscode:mcp/install?")).toBe(true);
    expect(JSON.parse(decodeURIComponent(href.slice("vscode:mcp/install?".length))))
      .toEqual({ name: "nousviz", type: "http", url: URL_ });
  });
});

describe("setup per app", () => {
  it("every app gives steps, and a key-mode setup never shows a real key unless given one", () => {
    for (const c of AI_CLIENTS) {
      for (const mode of ["signin", "key"] as const) {
        if ((mode === "signin" && !c.signin) || (mode === "key" && !c.key)) continue;
        const s = c.setup({ mcpUrl: URL_, mode });
        expect(s.steps.length).toBeGreaterThan(0);
        const text = JSON.stringify(s);
        expect(text).toContain(URL_);
        if (mode === "key") expect(text).toContain(["codex", "python", "typescript"].includes(c.id) ? KEY_ENV_VAR : KEY_PLACEHOLDER);
      }
    }
  });

  it("Claude Code: sign-in adds the server; key mode adds the header", () => {
    expect(client("claude-code").setup({ mcpUrl: URL_, mode: "signin" }).snippets[0].value)
      .toBe(`claude mcp add --transport http nousviz ${URL_}`);
    expect(client("claude-code").setup({ mcpUrl: URL_, mode: "key", key: "nv_x" }).snippets[0].value)
      .toContain('--header "Authorization: Bearer nv_x"');
  });

  it("file snippets are valid JSON where the format is JSON", () => {
    for (const id of ["cursor", "vscode", "gemini-cli", "windsurf"]) {
      const sn = client(id).setup({ mcpUrl: URL_, mode: "key", key: "nv_y" }).snippets.find(s => s.kind === "file")!;
      expect(() => JSON.parse(sn.value)).not.toThrow();
      expect(sn.value).toContain("Bearer nv_y");
    }
  });
});

describe("buttons that open the app", () => {
  it("Cursor and VS Code add NousViz; Claude and ChatGPT open their settings", () => {
    const link = (id: string) => client(id).setup({ mcpUrl: URL_, mode: "signin" }).installLink;
    expect(link("cursor")).toMatchObject({ adds: true });
    expect(link("vscode")).toMatchObject({ adds: true });
    expect(link("claude")).toEqual({ label: "Open Claude connectors", href: CLAUDE_CONNECTORS_URL, adds: false });
    expect(link("chatgpt")).toMatchObject({ href: CHATGPT_APPS_URL, adds: false });
    expect(link("claude-code")).toBeUndefined();   // a CLI: the command is the one step
  });

  it("Codex adds the server with its own command, and signs in with another", () => {
    const s = client("codex").setup({ mcpUrl: URL_, mode: "signin" });
    expect(s.snippets.map(x => x.value)).toEqual([`codex mcp add nousviz --url ${URL_}`, "codex mcp login nousviz"]);
  });
});

describe("custom agents", () => {
  it("have their own tab: any MCP client, Python, TypeScript and curl", () => {
    expect(GROUPS.map(g => g.id)).toContain("custom");
    expect(AI_CLIENTS.filter(c => c.group === "custom").map(c => c.id)).toEqual(["custom", "python", "typescript", "curl"]);
  });

  it("the generic config is valid JSON and carries the key only in key mode", () => {
    const file = (mode: "signin" | "key") =>
      JSON.parse(client("custom").setup({ mcpUrl: URL_, mode, key: "nv_k" }).snippets.find(s => s.kind === "file")!.value);
    expect(file("signin")).toEqual({ mcpServers: { nousviz: { type: "http", url: URL_ } } });
    expect(file("key").mcpServers.nousviz.headers).toEqual({ Authorization: "Bearer nv_k" });
  });

  it("code snippets read the key from the environment, never inline", () => {
    for (const id of ["python", "typescript"]) {
      const code = client(id).setup({ mcpUrl: URL_, mode: "key", key: "nv_secret" }).snippets[0].value;
      expect(code).toContain(URL_);
      expect(code).toContain(KEY_ENV_VAR);
      expect(code).not.toContain("nv_secret");
    }
  });
});

describe("logos", () => {
  it("every app has one, and none carries script, links or event handlers", () => {
    for (const c of AI_CLIENTS) {
      const icon = AI_CLIENT_ICONS[c.id];
      expect(icon, c.id).toBeTruthy();
      expect(icon.viewBox).toMatch(/^[\d.]+ [\d.]+ [\d.]+ [\d.]+$/);
      expect(icon.body).not.toMatch(/<script|\son\w+=|href="http|<image|<foreignObject/i);
    }
  });
});

describe("availability", () => {
  it("public https: assistants sign in, coding tools sign in, automation uses keys", () => {
    expect(availability(client("claude"), PUBLIC)).toEqual({ ok: true, mode: "signin" });
    expect(availability(client("cursor"), PUBLIC)).toEqual({ ok: true, mode: "signin" });
    expect(availability(client("n8n"), PUBLIC)).toMatchObject({ ok: true, mode: "key" });
  });

  it("a LAN server without https: no cloud assistants, coding tools fall back to keys", () => {
    const claude = availability(client("claude"), LAN);
    expect(claude.ok).toBe(false);
    const cursor = availability(client("cursor"), LAN);
    expect(cursor).toMatchObject({ ok: true, mode: "key" });
    expect(availability(client("zapier"), LAN).ok).toBe(false);   // Zapier runs in the cloud
    expect(availability(client("n8n"), LAN)).toMatchObject({ ok: true, mode: "key" });
  });

  it("this machine (localhost): coding tools can still sign in", () => {
    expect(availability(client("claude-code"), LOCAL)).toEqual({ ok: true, mode: "signin" });
    expect(availability(client("chatgpt"), LOCAL).ok).toBe(false);
  });
});

describe("consentBrand", () => {
  it("gives a maker's logo only to apps served from the maker's domain", () => {
    expect(consentBrand({ name: "Claude Code", verified_host: "claude.ai" })).toBe("claude-code");
    expect(consentBrand({ name: "Claude", verified_host: "claude.ai" })).toBe("claude");
    expect(consentBrand({ name: "ChatGPT", verified_host: "chatgpt.com" })).toBe("chatgpt");
    expect(consentBrand({ name: "Codex", verified_host: "auth.openai.com" })).toBe("codex");
    expect(consentBrand({ name: "Cursor", verified_host: "cursor.com" })).toBe("cursor");
  });

  it("never gives a brand to a self-registered or look-alike app", () => {
    expect(consentBrand({ name: "Claude Code", verified_host: null })).toBe("custom");
    expect(consentBrand({ name: "Claude Code", verified_host: "claude.ai.evil.com" })).toBe("custom");
    expect(consentBrand({ name: "Claude", verified_host: "notclaude.ai" })).toBe("custom");
    expect(consentBrand({ name: "My agent", verified_host: "example.com" })).toBe("custom");
    expect(consentBrand({ name: "Some app", verified_host: "google.com" })).toBe("custom");
  });
});
