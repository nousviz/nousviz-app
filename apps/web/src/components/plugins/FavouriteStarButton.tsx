import { Star } from "lucide-react";
import { useFavouritePlugins } from "@/hooks/useFavouritePlugins";
import { cn } from "@/lib/utils";

/**
 * Star toggle for one installed plugin: filled in the theme's warning colour when it is a favourite.
 * Shared by the Installed page and the Marketplace cards so both read the
 * same list (and update each other and the sidebar at once).
 */
export default function FavouriteStarButton({
  pluginId,
  pluginName,
  size = "md",
}: {
  pluginId: string;
  pluginName: string;
  /** "md" matches the Installed page's 32px icon buttons; "sm" fits a card footer. */
  size?: "sm" | "md";
}) {
  const { isFavourite, toggle } = useFavouritePlugins();
  const on = isFavourite(pluginId);

  return (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation(); // a Marketplace card opens its details on click
        toggle(pluginId);
      }}
      aria-pressed={on}
      title={on ? `Remove ${pluginName} from favourites` : `Add ${pluginName} to favourites`}
      className={cn(
        "flex items-center justify-center rounded-md transition-colors",
        size === "md" ? "h-8 w-8" : "h-6 w-6",
        on
          ? "bg-warning/15 hover:bg-warning/25 text-warning"
          : size === "md"
            ? "bg-secondary hover:bg-secondary/80 text-muted-foreground hover:text-foreground"
            : "text-muted-foreground hover:text-foreground hover:bg-secondary/80",
      )}
    >
      <Star className={cn(size === "md" ? "w-3.5 h-3.5" : "w-3 h-3", on && "fill-warning")} />
    </button>
  );
}
