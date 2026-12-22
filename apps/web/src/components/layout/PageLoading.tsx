import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/Skeleton";

/**
 * Shown in the page area while a page's code downloads (pages load on
 * demand). Usually that takes well under 200ms, so it stays empty for the
 * first 200ms to avoid a flash on every navigation, then shows a skeleton
 * the shape of a page header and a few cards.
 */
export default function PageLoading() {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setVisible(true), 200);
    return () => clearTimeout(t);
  }, []);
  if (!visible) return null;
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading page">
      <div className="flex items-center justify-between gap-4">
        <Skeleton className="h-5 w-72" />
        <Skeleton className="h-9 w-32" />
      </div>
      <Skeleton className="h-28 w-full" />
      <Skeleton className="h-28 w-full" />
      <Skeleton className="h-28 w-full" />
    </div>
  );
}
