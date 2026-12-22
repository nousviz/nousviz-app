/**
 * UI refresh, phase 2: status colours come from the theme.
 *
 * Backgrounds, borders, rings and fills for a status use the theme tokens
 * (`bg-danger/10`, `border-warning/30`, `bg-success`, ...) so every palette
 * can restyle them. Before, the app had about 515 fixed shades such as
 * `bg-red-500/10`, which looked the same in every theme. Category colours
 * (purple for roles, for example) are not status colours and stay as they
 * are. A line that genuinely needs a fixed shade can carry
 * `palette-ok: <reason>`; the two impersonation banners are loud on purpose
 * and are listed below.
 *
 * Run: npx vitest run --environment node src/lib/status-colour-guard.test.ts
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const STATUS_HUES = "red|rose|green|emerald|blue|sky|yellow|amber|orange";
const RAW = new RegExp(
  `(?<![\\w-])(?:[a-z-]+:)*(?:bg|border|ring|fill)-(?:${STATUS_HUES})-\\d{2,3}(?:/\\d+)?(?![\\w-])`,
  "g",
);

// Deliberately high-contrast banners that must stand out from any theme.
const ALLOWED_FILES = new Set([
  "components/layout/ImpersonationBanner.tsx",
  "components/layout/ImpersonationExpiredToast.tsx",
]);

export function rawStatusClasses(line: string): string[] {
  if (line.includes("palette-ok:")) return [];
  return [...line.matchAll(RAW)].map((m) => m[0]);
}

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) return name === "node_modules" ? [] : files(p);
    return /\.tsx$/.test(name) && !/\.test\.tsx$/.test(name) ? [p] : [];
  });
}

// `bg-[hsl(var(--x))/0.5]` compiles to `hsl(var(--x))/0.5`, which is not valid
// CSS, so the browser drops it (the sidebar hover never showed). Write the
// opacity outside the brackets, or use the theme name: `bg-sidebar-accent/50`.
const BROKEN_ALPHA = /\[hsla?\(var\(--[\w-]+\)\)\/[\d.]+\]/g;

export function brokenAlphaClasses(line: string): string[] {
  return [...line.matchAll(BROKEN_ALPHA)].map((m) => m[0]);
}

describe("status colour guard", () => {
  it("flags fixed status shades and accepts tokens, categories and marked lines", () => {
    expect(rawStatusClasses('className="bg-red-500/10 border-red-500/30"')).toEqual([
      "bg-red-500/10",
      "border-red-500/30",
    ]);
    expect(rawStatusClasses('className="hover:bg-blue-800 dark:bg-amber-400"')).toEqual([
      "hover:bg-blue-800",
      "dark:bg-amber-400",
    ]);
    expect(rawStatusClasses('className="bg-danger/10 border-warning/30 bg-success"')).toEqual([]);
    expect(rawStatusClasses('className="bg-purple-500/10 text-purple-700"')).toEqual([]);
    expect(rawStatusClasses('className="bg-red-500" // palette-ok: brand logo')).toEqual([]);
  });

  it("no source file uses a fixed status shade", () => {
    const hits: string[] = [];
    for (const f of files(SRC)) {
      const rel = relative(SRC, f);
      if (ALLOWED_FILES.has(rel)) continue;
      readFileSync(f, "utf8").split("\n").forEach((line, i) => {
        for (const c of rawStatusClasses(line)) hits.push(`${rel}:${i + 1}  ${c}`);
      });
    }
    expect(hits, `Use bg-/border-{info,success,warning,danger} tokens:\n${hits.join("\n")}`).toEqual([]);
  });
});

describe("colour opacity guard", () => {
  it("flags an opacity written inside the brackets", () => {
    expect(brokenAlphaClasses('className="hover:bg-[hsl(var(--sidebar-accent))/0.5]"')).toEqual([
      "[hsl(var(--sidebar-accent))/0.5]",
    ]);
    expect(brokenAlphaClasses('className="bg-[hsl(var(--primary))]/15 bg-sidebar-accent/50"')).toEqual([]);
  });

  it("no source file writes an opacity inside the brackets", () => {
    const hits: string[] = [];
    for (const f of files(SRC)) {
      readFileSync(f, "utf8").split("\n").forEach((line, i) => {
        for (const c of brokenAlphaClasses(line)) hits.push(`${relative(SRC, f)}:${i + 1}  ${c}`);
      });
    }
    expect(hits, `Use bg-<token>/50 instead:\n${hits.join("\n")}`).toEqual([]);
  });
});
