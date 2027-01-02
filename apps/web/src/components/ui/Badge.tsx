import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * Small status or category label. Tones use the theme's status colours, so
 * every palette and the light theme read correctly. Sentence case, 11px:
 * no all-caps, no 9 to 10px text.
 */
export const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-4 whitespace-nowrap [&_svg]:w-3 [&_svg]:h-3",
  {
    variants: {
      tone: {
        neutral: "bg-secondary text-muted-foreground border-border",
        info: "bg-info/10 text-info-foreground border-info/25",
        success: "bg-success/10 text-success-foreground border-success/25",
        warning: "bg-warning/10 text-warning-foreground border-warning/25",
        danger: "bg-danger/10 text-danger-foreground border-danger/25",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
