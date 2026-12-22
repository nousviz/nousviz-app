import { Link, useLocation } from "react-router-dom";
import { Compass, Home, Search } from "lucide-react";
import { useMarkBootReadyOnMount } from "@/components/layout/BootCoordinator";
import { buttonVariants } from "@/components/ui/Button";

/**
 * Shown for any address inside the app that no route matches: an old
 * bookmark, a page that was removed, a mistyped link. Before this, such an
 * address rendered a blank page.
 */
export default function NotFoundPage() {
  useMarkBootReadyOnMount();
  const { pathname } = useLocation();

  // The top bar listens for Ctrl/Cmd+K; send the same keystroke so the
  // button opens the very same search.
  const openSearch = () => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, metaKey: true }));
  };

  return (
    <div className="max-w-[560px] mx-auto py-20 text-center space-y-5">
      <div className="h-12 w-12 rounded-lg bg-secondary text-muted-foreground flex items-center justify-center mx-auto">
        <Compass className="w-6 h-6" />
      </div>
      <div className="space-y-2">
        <h2 className="font-display text-section-header text-foreground">Page not found</h2>
        <p className="text-sm text-muted-foreground font-body">
          Nothing lives at <span className="font-mono-deck text-foreground break-all">{pathname}</span>.
          It may have moved or been removed.
        </p>
      </div>
      <div className="flex items-center justify-center gap-2">
        <Link
          to="/"
          className={buttonVariants({ variant: "primary", size: "md" })}
        >
          <Home className="w-4 h-4" /> Go to Home
        </Link>
        <button
          type="button"
          onClick={openSearch}
          className={buttonVariants({ variant: "secondary", size: "md" })}
        >
          <Search className="w-4 h-4" /> Search pages
        </button>
      </div>
    </div>
  );
}
