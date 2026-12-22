import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface TooltipProps {
  /** What the control does, in a few words. Screen readers get this from the
   *  control's own aria-label; the bubble is visual only. */
  label: ReactNode;
  children: ReactNode;
  /** Where the bubble opens: below (default), above (controls at the bottom
   *  of the screen) or to the right (the minimized sidebar). */
  side?: "bottom" | "top" | "right";
  /** For top and bottom: "center" (default) under the middle of the control;
   *  "start" / "end" lined up with its left / right edge, for controls at the
   *  edge of the screen. */
  align?: "center" | "start" | "end";
  /** Hide the bubble, e.g. while the control's own menu is open. */
  hidden?: boolean;
  /** Classes for the wrapper, e.g. responsive visibility ("hidden sm:inline-flex"). */
  className?: string;
}

/**
 * A small label under an icon button. It shows after a short pause on hover
 * and straight away on keyboard focus, replacing the browser's native `title`
 * tooltip, which is slow, unstyled and never shows for keyboard users.
 */
export function Tooltip({ label, children, side = "bottom", align = "center", hidden, className }: TooltipProps) {
  return (
    <span className={cn("relative inline-flex group/tip", className)}>
      {children}
      {!hidden && (
        <span
          aria-hidden="true"
          className={cn(
            "pointer-events-none absolute z-50 whitespace-nowrap rounded-md",
            "bg-foreground px-2 py-1 text-[11px] font-medium leading-4 text-background shadow-md",
            "opacity-0 transition-opacity duration-150",
            "group-hover/tip:opacity-100 group-hover/tip:delay-300",
            "group-has-[:focus-visible]/tip:opacity-100 group-has-[:focus-visible]/tip:delay-0",
            side === "right"
              ? "left-full ml-2 top-1/2 -translate-y-1/2"
              : cn(side === "top" ? "bottom-full mb-2" : "top-full mt-2", align === "center" ? "left-1/2 -translate-x-1/2" : align === "start" ? "left-0" : "right-0"),
          )}
        >
          {label}
        </span>
      )}
    </span>
  );
}
