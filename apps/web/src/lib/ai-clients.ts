/**
 * B358: how each AI app connects to the NousViz MCP server.
 *
 * Pure data + string builders (no React) so Settings → AI integrations stays
 * a renderer and this file is unit-tested. Two ways in:
 *
 *  - "signin": the app discovers NousViz's OAuth server from the MCP URL and
 *    opens a browser to sign in and approve (the default, like PostHog,
 *    Amplitude, Mixpanel). Needs https, or a server on this machine.
 *  - "key":    one of your API keys from Settings → Security, sent as
 *    `Authorization: Bearer …`, for automation tools and for servers without
 *    https (e.g. a LAN box). The same NousViz key works in every app.
 *
 * Cloud assistants (claude.ai, ChatGPT) connect from their own servers, so
 * they also need a public https address.
 */

export type ClientGroup = "assistant" | "coding" | "automation" | "custom";
export type AuthMode = "signin" | "key";

export interface Snippet {
  label: string;
  /** "command" for a terminal line, "file" for config file contents. */
  kind: "command" | "file" | "text";
  /** Where it goes, e.g. "~/.cursor/mcp.json". */
  where?: string;
  value: string;
}

export interface ClientSetup {
  /** A button that opens the app: an install link that adds NousViz in one
   *  click (cursor://, vscode:), or the app's own settings page to paste the
   *  URL into (Claude, ChatGPT). */
  installLink?: { label: string; href: string; adds: boolean };
  steps: string[];
  snippets: Snippet[];
}

export interface AiClient {
  id: string;
  name: string;
  group: ClientGroup;
  blurb: string;
  /** Connects from the vendor's cloud: needs a public https server. */
  cloud: boolean;
  /** Supports signing in (OAuth) to MCP servers. */
  signin: boolean;
  /** Supports a bearer header (API key). */
  key: boolean;
  docs?: string;
  setup: (ctx: SetupContext) => ClientSetup;
}

export interface SetupContext {
  mcpUrl: string;
  mode: AuthMode;
  /** The API key when mode is "key", if pasted; a placeholder otherwise. */
  key?: string;
}

export const SERVER_NAME = "nousviz";
export const KEY_PLACEHOLDER = "<your API key>";
export const KEY_ENV_VAR = "NOUSVIZ_API_KEY";
export const CLAUDE_CONNECTORS_URL = "https://claude.ai/customize/connectors";
export const CHATGPT_APPS_URL = "https://chatgpt.com/#settings/Connectors/Advanced";

function bearer(ctx: SetupContext): string {
  return `Bearer ${ctx.key || KEY_PLACEHOLDER}`;
}

function json(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

/** UTF-8 safe base64 (Cursor's install link carries base64 JSON). */
export function base64Json(value: unknown): string {
  const bytes = new TextEncoder().encode(JSON.stringify(value));
  let bin = "";
  bytes.forEach(b => { bin += String.fromCharCode(b); });
  return btoa(bin);
}

export function cursorInstallLink(ctx: SetupContext): string {
  const config: Record<string, unknown> = { url: ctx.mcpUrl };
  if (ctx.mode === "key") config.headers = { Authorization: bearer(ctx) };
  return `cursor://anysphere.cursor-deeplink/mcp/install?name=${SERVER_NAME}&config=${encodeURIComponent(base64Json(config))}`;
}

export function vscodeInstallLink(ctx: SetupContext): string {
  const config: Record<string, unknown> = { name: SERVER_NAME, type: "http", url: ctx.mcpUrl };
  if (ctx.mode === "key") config.headers = { Authorization: bearer(ctx) };
  return `vscode:mcp/install?${encodeURIComponent(JSON.stringify(config))}`;
}

export const AI_CLIENTS: AiClient[] = [
  {
    id: "claude",
    name: "Claude",
    group: "assistant",
    blurb: "claude.ai, Claude Desktop and mobile",
    cloud: true, signin: true, key: false,
    docs: "https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp",
    setup: ctx => ({
      installLink: { label: "Open Claude connectors", href: CLAUDE_CONNECTORS_URL, adds: false },
      steps: [
        "Open Claude's connectors (Customize → Connectors). On a Team or Enterprise plan an owner adds it under Organization settings → Connectors.",
        "Click +, then Add custom connector. Name it NousViz and paste the server URL below.",
        "Click Add, then Connect. Sign in to NousViz and approve what Claude may read.",
        "In a chat, turn NousViz on from the tools menu and ask a question about your data.",
      ],
      snippets: [{ label: "Server URL", kind: "text", value: ctx.mcpUrl }],
    }),
  },
  {
    id: "chatgpt",
    name: "ChatGPT",
    group: "assistant",
    blurb: "Custom MCP apps (plan permitting)",
    cloud: true, signin: true, key: false,
    docs: "https://help.openai.com/en/articles/12584461",
    setup: ctx => ({
      installLink: { label: "Open ChatGPT settings", href: CHATGPT_APPS_URL, adds: false },
      steps: [
        "Open ChatGPT's settings and turn on Developer mode (Apps → Advanced settings).",
        "Create a custom MCP server: name it NousViz, paste the server URL below, choose OAuth.",
        "Create it, then sign in to NousViz and approve what ChatGPT may read.",
        "Custom MCP servers depend on your ChatGPT plan and workspace settings.",
      ],
      snippets: [{ label: "Server URL", kind: "text", value: ctx.mcpUrl }],
    }),
  },
  {
    id: "claude-code",
    name: "Claude Code",
    group: "coding",
    blurb: "Terminal and IDE",
    cloud: false, signin: true, key: true,
    docs: "https://docs.claude.com/en/docs/claude-code/mcp",
    setup: ctx => ctx.mode === "signin"
      ? {
          steps: ["Run this in a terminal.", "In Claude Code, run /mcp, pick nousviz and choose Authenticate. Your browser opens to sign in."],
          snippets: [{ label: "Add the server", kind: "command", value: `claude mcp add --transport http ${SERVER_NAME} ${ctx.mcpUrl}` }],
        }
      : {
          steps: ["Run this in a terminal, with your API key in place of the placeholder. Claude Code keeps it in its settings."],
          snippets: [{ label: "Add the server", kind: "command",
            value: `claude mcp add --transport http ${SERVER_NAME} ${ctx.mcpUrl} --header "Authorization: ${bearer(ctx)}"` }],
        },
  },
  {
    id: "cursor",
    name: "Cursor",
    group: "coding",
    blurb: "One-click install",
    cloud: false, signin: true, key: true,
    docs: "https://cursor.com/docs/mcp/install-links",
    setup: ctx => {
      const entry: Record<string, unknown> = { url: ctx.mcpUrl };
      if (ctx.mode === "key") entry.headers = { Authorization: bearer(ctx) };
      return {
        installLink: { label: "Add to Cursor", href: cursorInstallLink(ctx), adds: true },
        steps: [
          "Click Add to Cursor: Cursor opens and asks you to confirm. Or add the entry below to your MCP settings.",
          ctx.mode === "signin" ? "Cursor shows Needs login next to nousviz: click it, sign in to NousViz in your browser, and you're back in Cursor." : "Cursor sends your API key with every request.",
        ],
        snippets: [{ label: "Or add manually", kind: "file", where: "~/.cursor/mcp.json", value: json({ mcpServers: { [SERVER_NAME]: entry } }) }],
      };
    },
  },
  {
    id: "vscode",
    name: "VS Code",
    group: "coding",
    blurb: "GitHub Copilot agent mode",
    cloud: false, signin: true, key: true,
    docs: "https://code.visualstudio.com/docs/copilot/customization/mcp-servers",
    setup: ctx => {
      const entry: Record<string, unknown> = { type: "http", url: ctx.mcpUrl };
      if (ctx.mode === "key") entry.headers = { Authorization: bearer(ctx) };
      return {
        installLink: { label: "Add to VS Code", href: vscodeInstallLink(ctx), adds: true },
        steps: [
          "Click Add to VS Code: VS Code opens and asks you to confirm. Or add the entry below to your workspace.",
          ctx.mode === "signin" ? "When the server starts, VS Code asks you to sign in to NousViz in your browser, then returns." : "VS Code sends your API key with every request.",
        ],
        snippets: [{ label: "Or add manually", kind: "file", where: ".vscode/mcp.json", value: json({ servers: { [SERVER_NAME]: entry } }) }],
      };
    },
  },
  {
    id: "codex",
    name: "Codex",
    group: "coding",
    blurb: "OpenAI's coding agent",
    cloud: false, signin: true, key: true,
    docs: "https://developers.openai.com/codex/mcp",
    setup: ctx => ctx.mode === "signin"
      ? {
          steps: ["Run these in a terminal. The second opens your browser to sign in to NousViz."],
          snippets: [
            { label: "Add the server", kind: "command", value: `codex mcp add ${SERVER_NAME} --url ${ctx.mcpUrl}` },
            { label: "Sign in", kind: "command", value: `codex mcp login ${SERVER_NAME}` },
          ],
        }
      : {
          steps: [`Run this in a terminal, and set ${KEY_ENV_VAR} to your API key in the shell Codex runs in.`],
          snippets: [{ label: "Add the server", kind: "command",
            value: `codex mcp add ${SERVER_NAME} --url ${ctx.mcpUrl} --bearer-token-env-var ${KEY_ENV_VAR}` }],
        },
  },
  {
    id: "gemini-cli",
    name: "Gemini CLI",
    group: "coding",
    blurb: "Google's terminal agent",
    cloud: false, signin: true, key: true,
    docs: "https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md",
    setup: ctx => {
      const entry: Record<string, unknown> = { httpUrl: ctx.mcpUrl };
      if (ctx.mode === "key") entry.headers = { Authorization: bearer(ctx) };
      return {
        steps: ctx.mode === "signin"
          ? ["Add this to your Gemini CLI settings.", `In Gemini CLI, run /mcp auth ${SERVER_NAME} to sign in.`]
          : ["Add this to your Gemini CLI settings."],
        snippets: [{ label: "Gemini settings", kind: "file", where: "~/.gemini/settings.json", value: json({ mcpServers: { [SERVER_NAME]: entry } }) }],
      };
    },
  },
  {
    id: "windsurf",
    name: "Windsurf",
    group: "coding",
    blurb: "Cascade agent",
    cloud: false, signin: true, key: true,
    docs: "https://docs.windsurf.com/windsurf/cascade/mcp",
    setup: ctx => {
      const entry: Record<string, unknown> = { serverUrl: ctx.mcpUrl };
      if (ctx.mode === "key") entry.headers = { Authorization: bearer(ctx) };
      return {
        steps: ["Add this to Windsurf's MCP config, then refresh the MCP servers list."],
        snippets: [{ label: "Windsurf MCP config", kind: "file", where: "~/.codeium/windsurf/mcp_config.json",
          value: json({ mcpServers: { [SERVER_NAME]: entry } }) }],
      };
    },
  },
  {
    id: "n8n",
    name: "n8n",
    group: "automation",
    blurb: "MCP Client Tool node",
    cloud: false, signin: false, key: true,
    docs: "https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.mcpclienttool/",
    setup: ctx => ({
      steps: [
        "Add an MCP Client Tool to your AI Agent node.",
        "Endpoint: the server URL below. Server transport: HTTP Streamable.",
        "Authentication: Bearer Auth, with your API key as the token.",
      ],
      snippets: [
        { label: "Endpoint", kind: "text", value: ctx.mcpUrl },
        { label: "Bearer token", kind: "text", value: ctx.key || KEY_PLACEHOLDER },
      ],
    }),
  },
  {
    id: "zapier",
    name: "Zapier",
    group: "automation",
    blurb: "MCP Client by Zapier",
    cloud: true, signin: false, key: true,
    docs: "https://help.zapier.com/hc/en-us/articles/38777069364109",
    setup: ctx => ({
      steps: [
        "In a Zap, add the MCP Client by Zapier action.",
        "Server URL: the URL below. Leave OAuth off and paste your API key as the bearer token.",
        "Zapier runs in the cloud, so your NousViz server must be reachable over public https.",
      ],
      snippets: [
        { label: "Server URL", kind: "text", value: ctx.mcpUrl },
        { label: "Bearer token", kind: "text", value: ctx.key || KEY_PLACEHOLDER },
      ],
    }),
  },
  {
    id: "custom",
    name: "Any MCP client",
    group: "custom",
    blurb: "Your own agent, or an app not listed",
    cloud: false, signin: true, key: true,
    docs: "https://modelcontextprotocol.io/docs/develop/connect-remote-servers",
    setup: ctx => {
      const entry: Record<string, unknown> = { type: "http", url: ctx.mcpUrl };
      if (ctx.mode === "key") entry.headers = { Authorization: bearer(ctx) };
      return {
        steps: ctx.mode === "signin"
          ? [
              "Point your client at the server URL. It speaks MCP over Streamable HTTP.",
              "Clients that support MCP sign-in find NousViz's sign-in server from the URL, open a browser to sign in, and refresh tokens on their own.",
              "Most MCP clients read a config of this shape:",
            ]
          : [
              "Point your client at the server URL and send your API key as a bearer token on every request.",
              "Most MCP clients read a config of this shape:",
            ],
        snippets: [
          { label: "Server URL", kind: "text", value: ctx.mcpUrl },
          { label: "MCP config", kind: "file", value: json({ mcpServers: { [SERVER_NAME]: entry } }) },
        ],
      };
    },
  },
  {
    id: "python",
    name: "Python",
    group: "custom",
    blurb: "Official MCP SDK",
    cloud: false, signin: false, key: true,
    docs: "https://github.com/modelcontextprotocol/python-sdk",
    setup: ctx => ({
      steps: [
        "Install the SDK (Python 3.11 or later): pip install mcp",
        `Set ${KEY_ENV_VAR} to your API key, then run this. Agent frameworks that take MCP servers accept the same URL and header.`,
      ],
      snippets: [{
        label: "nousviz_agent.py", kind: "file",
        value: [
          "import asyncio",
          "import os",
          "",
          "import httpx2",
          "from mcp import Client",
          "",
          "",
          "class NousVizKey(httpx2.Auth):",
          "    def auth_flow(self, request):",
          `        request.headers["Authorization"] = f"Bearer {os.environ['${KEY_ENV_VAR}']}"`,
          "        yield request",
          "",
          "",
          "async def main():",
          `    async with Client("${ctx.mcpUrl}", auth=NousVizKey()) as client:`,
          "        tools = await client.list_tools()",
          "        print([t.name for t in tools.tools])",
          '        result = await client.call_tool("nousviz_whoami", {})',
          "        print(result.content[0].text)",
          "",
          "",
          "asyncio.run(main())",
        ].join("\n"),
      }],
    }),
  },
  {
    id: "typescript",
    name: "TypeScript",
    group: "custom",
    blurb: "Official MCP SDK",
    cloud: false, signin: false, key: true,
    docs: "https://github.com/modelcontextprotocol/typescript-sdk",
    setup: ctx => ({
      steps: [
        "Install the SDK: npm install @modelcontextprotocol/sdk",
        `Set ${KEY_ENV_VAR} to your API key, then run this as an ES module (Node 18 or later).`,
      ],
      snippets: [{
        label: "nousviz-agent.mjs", kind: "file",
        value: [
          'import { Client } from "@modelcontextprotocol/sdk/client/index.js";',
          'import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";',
          "",
          `const transport = new StreamableHTTPClientTransport(new URL("${ctx.mcpUrl}"), {`,
          `  requestInit: { headers: { Authorization: \`Bearer \${process.env.${KEY_ENV_VAR}}\` } },`,
          "});",
          'const client = new Client({ name: "my-agent", version: "1.0.0" });',
          "await client.connect(transport);",
          "",
          "const { tools } = await client.listTools();",
          "console.log(tools.map(t => t.name));",
          'const result = await client.callTool({ name: "nousviz_whoami", arguments: {} });',
          "console.log(result.content[0].text);",
          "await client.close();",
        ].join("\n"),
      }],
    }),
  },
  {
    id: "curl",
    name: "HTTP / curl",
    group: "custom",
    blurb: "Raw JSON-RPC, any language",
    cloud: false, signin: false, key: true,
    docs: "https://modelcontextprotocol.io/specification/2025-11-25/basic/transports",
    setup: ctx => ({
      steps: [
        "Every call is one JSON-RPC message POSTed to the server URL, with your API key as a bearer token.",
        "This lists the tools; tools/call with a tool name runs one:",
      ],
      snippets: [
        {
          label: "List the tools", kind: "command",
          value: `curl -s ${ctx.mcpUrl} -H "Authorization: ${bearer(ctx)}" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`,
        },
        {
          label: "Call a tool", kind: "command",
          value: `curl -s ${ctx.mcpUrl} -H "Authorization: ${bearer(ctx)}" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"nousviz_whoami","arguments":{}}}'`,
        },
      ],
    }),
  },
];

export interface Reachability {
  https: boolean;
  host_kind: "localhost" | "private" | "public" | string;
  cloud_apps: boolean;
  oauth: boolean;
}

export type Availability =
  | { ok: true; mode: AuthMode; note?: string }
  | { ok: false; reason: string };

/** Can `client` connect to a server with this reachability, and how? */
export function availability(client: AiClient, reach: Reachability): Availability {
  if (client.cloud && !reach.cloud_apps) {
    return {
      ok: false,
      reason: reach.https
        ? `${client.name} connects from the internet, and this server's address isn't public.`
        : `${client.name} connects from the internet and needs this server on public https. Use a coding tool on this network, or put NousViz behind https.`,
    };
  }
  if (client.signin && reach.oauth) return { ok: true, mode: "signin" };
  if (client.key) {
    return {
      ok: true, mode: "key",
      note: client.signin ? "Signing in needs https, so on this server you connect with an API key." : undefined,
    };
  }
  return { ok: false, reason: `${client.name} needs sign-in, which needs this server on https.` };
}

export const GROUPS: { id: ClientGroup; label: string; hint: string }[] = [
  { id: "assistant", label: "Assistants", hint: "Chat with your data" },
  { id: "coding", label: "Coding tools", hint: "Use data while you build" },
  { id: "automation", label: "Automation", hint: "Scheduled and scripted use" },
  { id: "custom", label: "Custom", hint: "Your own agent or code" },
];

// ── Which logo an app signing in gets (consent screen) ──────────────────

/** Brands an app can prove by where its client metadata document is served
 *  (OAuth client ID metadata documents). `name` tells two apps of one maker
 *  apart, e.g. Claude Code from Claude. */
const BRAND_HOSTS: { hosts: string[]; brand: (name: string) => string | null }[] = [
  { hosts: ["claude.ai", "anthropic.com", "claude.com"], brand: (n) => (/\bcode\b/i.test(n) ? "claude-code" : "claude") },
  { hosts: ["chatgpt.com", "openai.com"], brand: (n) => (/codex/i.test(n) ? "codex" : "chatgpt") },
  { hosts: ["cursor.com", "cursor.sh"], brand: () => "cursor" },
  { hosts: ["vscode.dev", "visualstudio.com"], brand: () => "vscode" },
  { hosts: ["windsurf.com", "codeium.com"], brand: () => "windsurf" },
  { hosts: ["n8n.io", "n8n.cloud"], brand: () => "n8n" },
  { hosts: ["zapier.com"], brand: () => "zapier" },
  { hosts: ["google.com"], brand: (n) => (/gemini/i.test(n) ? "gemini-cli" : null) },
];

function onHost(host: string, domain: string): boolean {
  return host === domain || host.endsWith(`.${domain}`);
}

/** The logo (an AI_CLIENT_ICONS key) for an app on the consent screen.
 *  Only an app whose metadata is served from its maker's own domain gets
 *  that maker's logo: a self-registered app can call itself anything, so it
 *  gets the generic MCP logo, never a brand it may be imitating. */
export function consentBrand(client: { name: string; verified_host?: string | null }): string {
  const host = (client.verified_host || "").toLowerCase();
  if (host) {
    for (const { hosts, brand } of BRAND_HOSTS) {
      if (hosts.some((d) => onHost(host, d))) return brand(client.name) ?? "custom";
    }
  }
  return "custom";
}
