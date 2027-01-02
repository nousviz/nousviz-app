/**
 * UX improvements: no browser pop-ups.
 *
 * Confirmations use the app's dialog (`useConfirm()` from
 * components/ui/ConfirmProvider) and results use its notifications
 * (`useToast()` from components/ui/Toast), not the browser's grey
 * confirm() / alert() / prompt() boxes, which look foreign, can't be
 * styled and block the whole tab. `await confirm({...})` from useConfirm
 * is fine; ConfirmProvider itself keeps window.confirm as the fallback for
 * code rendered outside the provider.
 *
 * Run: npx vitest run --environment node src/lib/no-browser-popups.test.ts
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const ALLOWED_FILES = new Set(["components/ui/ConfirmProvider.tsx"]);

/** Browser pop-up calls on one line of code (comments are skipped). */
export function popupCalls(line: string): string[] {
  const code = line.replace(/\/\/.*$/, "").replace(/\/\*.*?\*\//g, "");
  if (/^\s*\*/.test(code)) return [];
  const found: string[] = [];
  for (const m of code.matchAll(/(?<![\w.$])(window\.)?(confirm|alert|prompt)\s*\(/g)) {
    const before = code.slice(0, m.index);
    // `await confirm({` is the app's useConfirm(), not the browser's.
    if (!m[1] && m[2] === "confirm" && /await\s+$/.test(before) && /^\s*\(\s*\{/.test(code.slice(m.index! + m[0].length - 1))) continue;
    found.push(m[0].replace(/\s*\($/, "("));
  }
  return found;
}

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) return name === "node_modules" ? [] : files(p);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [p] : [];
  });
}

describe("no browser pop-ups", () => {
  it("recognises the browser calls and lets useConfirm through", () => {
    expect(popupCalls(`if (!confirm("Delete?")) return;`)).toEqual(["confirm("]);
    expect(popupCalls(`window.alert(msg);`)).toEqual(["window.alert("]);
    expect(popupCalls(`const name = prompt("Name?");`)).toEqual(["prompt("]);
    expect(popupCalls(`if (!(await confirm({ title: "Delete?" }))) return;`)).toEqual([]);
    expect(popupCalls(`toast.error("x"); // was alert(x)`)).toEqual([]);
    expect(popupCalls(`const ok = await confirm({`)).toEqual([]);
  });

  it("no source file opens confirm(), alert() or prompt()", () => {
    const hits: string[] = [];
    for (const file of files(SRC)) {
      const rel = relative(SRC, file).split("\\").join("/");
      if (ALLOWED_FILES.has(rel)) continue;
      // Blank out block comments, keeping their line breaks so numbers match.
      const text = readFileSync(file, "utf8").replace(/\/\*[\s\S]*?\*\//g, (c) => c.replace(/[^\n]/g, " "));
      text.split("\n").forEach((line, i) => {
        for (const call of popupCalls(line)) hits.push(`${rel}:${i + 1}  ${call}`);
      });
    }
    expect(hits, "Use useConfirm() / useToast() instead:\n" + hits.join("\n")).toEqual([]);
  });
});
