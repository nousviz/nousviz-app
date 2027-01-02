import { Plug } from "lucide-react";
import { cn } from "@/lib/utils";
import { resolveIcon } from "@/lib/pluginIcons";

/**
 * A plugin's icon, as its manifest names it (a plug when it names none),
 * drawn like every other icon in the app: in the surrounding text colour, so
 * it follows the theme. `sm` is the sidebar's bare 16px menu icon; `md` sits
 * on the same neutral tile other pages use for icons (Connections, Alerts).
 */
export default function PluginAvatar({
  icon,
  size = "md",
  className,
}: {
  /** The icon name from the plugin's manifest, if any. */
  icon?: string;
  size?: "sm" | "md";
  className?: string;
}) {
  const Icon = resolveIcon(icon, Plug);
  if (size === "sm") {
    return (
      <span aria-hidden className={cn("w-4 h-4 shrink-0", className)}>
        <Icon className="w-4 h-4" />
      </span>
    );
  }
  return (
    <span
      aria-hidden
      className={cn(
        "inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground",
        className,
      )}
    >
      <Icon className="w-5 h-5" />
    </span>
  );
}
