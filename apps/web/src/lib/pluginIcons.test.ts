import { readdirSync, readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { AlertTriangle, BarChart2, Gift, Mail, Plug, Puzzle } from "lucide-react";
import { findIcon, iconKey, PLUGIN_ICON_MAP, resolveIcon } from "./pluginIcons";

describe("plugin icon names", () => {
  it.each([
    ["bar-chart-2", "BarChart2"],
    ["alert-triangle", "AlertTriangle"],
    ["mail", "Mail"],
    ["BarChart2", "BarChart2"],
    ["Database", "Database"],
    [" globe ", "Globe"],
  ])("%s → %s", (name, key) => {
    expect(iconKey(name)).toBe(key);
  });

  it("finds an icon written either way", () => {
    expect(resolveIcon("bar-chart-2")).toBe(BarChart2);
    expect(resolveIcon("BarChart2")).toBe(BarChart2);
    expect(resolveIcon("alert-triangle")).toBe(AlertTriangle);
    expect(resolveIcon("mail")).toBe(Mail);
    expect(resolveIcon("gift")).toBe(Gift);
  });

  it("falls back when the name is missing or unknown", () => {
    expect(resolveIcon(undefined)).toBe(Puzzle);
    expect(resolveIcon("no-such-icon")).toBe(Puzzle);
    expect(resolveIcon("no-such-icon", Plug)).toBe(Plug);
    expect(findIcon("no-such-icon")).toBeNull();
    expect(findIcon(undefined)).toBeNull();
  });

  it("knows every icon the bundled plugins declare", () => {
    const root = join(__dirname, "../../../../plugins");
    const missing: string[] = [];
    for (const group of ["installed", "official", "utilities"]) {
      const dir = join(root, group);
      if (!existsSync(dir)) continue;
      for (const plugin of readdirSync(dir)) {
        const manifest = join(dir, plugin, "plugin.yaml");
        if (!existsSync(manifest)) continue;
        // The plugin's own icon and its action and menu icons.
        for (const m of readFileSync(manifest, "utf8").matchAll(/^\s*icon:\s*['"]?([A-Za-z0-9-]+)/gm)) {
          if (!PLUGIN_ICON_MAP[iconKey(m[1])]) missing.push(`${group}/${plugin}: ${m[1]}`);
        }
      }
    }
    expect(missing, `Add these to PLUGIN_ICON_MAP:\n${missing.join("\n")}`).toEqual([]);
  });
});
