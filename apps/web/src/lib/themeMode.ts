/**
 * Light/dark follows the colour palette: each palette is either light or
 * dark. The light/dark switch (sidebar footer, Settings) goes back to the
 * last palette you used in that mode, so a round trip from Nord to Light and
 * back lands on Nord again, not on the default dark palette.
 */

export type Mode = "light" | "dark";

export const LIGHT_PALETTES = ["default-light", "paper", "solarized"] as const;

export const DEFAULT_PALETTE: Record<Mode, string> = { light: "default-light", dark: "sovereign" };

export const LAST_PALETTE_KEY: Record<Mode, string> = {
  light: "nousviz-last-light-palette",
  dark: "nousviz-last-dark-palette",
};

export function modeOf(palette: string): Mode {
  return (LIGHT_PALETTES as readonly string[]).includes(palette) ? "light" : "dark";
}

/** The palette to switch to for `mode`: the last one used in that mode, if it is still a palette of that mode. */
export function paletteForMode(mode: Mode, lastUsed: string | null | undefined, known: readonly string[]): string {
  return lastUsed && known.includes(lastUsed) && modeOf(lastUsed) === mode ? lastUsed : DEFAULT_PALETTE[mode];
}
