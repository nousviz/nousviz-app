import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * What a list shows when it has nothing in it: what belongs here, and the
 * one action that fills it. Never just "No items."
 */
export function EmptyState({
  icon,
  title,
  description,
  action,
  compact = false,
  className,
}: {
  icon?: React.ReactNode;
  title: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  /** Smaller padding, for empty states inside a card. */
  compact?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center text-center",
        compact ? "py-8 px-4 gap-2" : "py-16 px-6 gap-3 rounded-lg border border-dashed border-border",
        className,
      )}
    >
      {icon && (
        <div className="h-10 w-10 rounded-lg bg-secondary text-muted-foreground flex items-center justify-center [&_svg]:w-5 [&_svg]:h-5">
          {icon}
        </div>
      )}
      <div className="space-y-1">
        <p className="font-display text-sm text-foreground">{title}</p>
        {description && <p className="text-sm text-muted-foreground max-w-sm">{description}</p>}
      </div>
      {action && <div className="mt-1">{action}</div>}
    </div>
  );
}
