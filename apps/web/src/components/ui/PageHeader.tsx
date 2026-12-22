import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * The line under the top bar: what the page is for, and its main actions.
 * The page's title lives in the top bar, so this never repeats it.
 * Stacks on phones.
 */
export function PageHeader({
  description,
  actions,
  className,
}: {
  description?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", className)}>
      {description ? <p className="text-sm text-muted-foreground max-w-prose">{description}</p> : <span />}
      {actions && <div className="flex flex-wrap items-center gap-2 sm:shrink-0">{actions}</div>}
    </div>
  );
}
