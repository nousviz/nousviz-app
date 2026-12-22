/**
 * Styles the app shipped before the UI refresh (phase 2), kept so plugin
 * screens keep them.
 *
 * Plugin screens (each plugin's `widget/`) are built on their own and use
 * the app's Tailwind classes. The app's CSS is built from its own source plus
 * the plugins present at build time (tailwind.config.ts `content`). A plugin
 * installed after the last build (setup.sh / update.sh) only gets the classes
 * the app itself uses. Phase 2 moved the app to theme colours, so without
 * this list classes such as `bg-red-500/15` would vanish for those plugins.
 *
 * 94 classes: every fixed status shade, 8 to 10px text size and the
 * retired corner sizes found in apps/web/src on main before phase 2.
 */
export const PLUGIN_COMPAT_CLASSES: string[] = [
  "before:bg-yellow-500/10", "bg-amber-400", "bg-amber-400/5",
  "bg-amber-500", "bg-amber-500/10", "bg-amber-500/15", "bg-amber-500/20",
  "bg-amber-500/5", "bg-amber-500/95", "bg-amber-950", "bg-blue-500",
  "bg-blue-500/10", "bg-blue-500/20", "bg-blue-500/5", "bg-blue-500/80",
  "bg-blue-600", "bg-blue-700", "bg-emerald-400", "bg-emerald-500/10",
  "bg-emerald-500/15", "bg-gray-500", "bg-green-400", "bg-green-400/60",
  "bg-green-500", "bg-green-500/10", "bg-green-500/15", "bg-green-500/5",
  "bg-green-500/70", "bg-orange-500/10", "bg-orange-500/5", "bg-red-400",
  "bg-red-500", "bg-red-500/10", "bg-red-500/15", "bg-red-500/5",
  "bg-red-500/80", "bg-red-700", "bg-rose-500/10", "bg-rose-500/15",
  "bg-sky-500/15", "bg-yellow-400", "bg-yellow-500", "bg-yellow-500/10",
  "bg-yellow-500/15", "bg-yellow-500/5", "bg-yellow-500/80",
  "border-amber-500/20", "border-amber-500/30", "border-amber-500/40",
  "border-amber-700", "border-blue-500/20", "border-blue-500/30",
  "border-blue-500/40", "border-emerald-500/20", "border-emerald-500/30",
  "border-emerald-500/40", "border-green-500/20", "border-green-500/30",
  "border-orange-500/20", "border-orange-500/30", "border-red-500/20",
  "border-red-500/30", "border-rose-500/30", "border-sky-500/30",
  "border-yellow-500/20", "border-yellow-500/30", "fill-yellow-400",
  "hover:bg-amber-500/20", "hover:bg-amber-500/30", "hover:bg-amber-950/90",
  "hover:bg-blue-500/20", "hover:bg-blue-500/30", "hover:bg-blue-800",
  "hover:bg-red-500/10", "hover:bg-red-500/20", "hover:bg-red-500/25",
  "hover:bg-red-800", "hover:bg-yellow-500/25", "hover:text-amber-950",
  "hover:text-red-600", "ring-amber-400/60", "ring-green-500/20",
  "rounded-2xl", "rounded-sm", "rounded-xl", "text-[10px]", "text-[8px]",
  "text-[9px]", "text-amber-50", "text-amber-950", "text-amber-950/70",
  "text-blue-600", "text-gray-400", "text-red-600",
];
