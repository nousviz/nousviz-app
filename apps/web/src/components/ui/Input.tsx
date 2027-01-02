import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * The app's one text-field style, for <input>, <select> and <textarea>:
 * the same border, background, placeholder colour and focus ring
 * everywhere. Sizes match the buttons, so a field and its button line up.
 *   xs   — 28px, compact filters and toolbars
 *   sm   — 32px, beside small buttons
 *   md   — 36px, forms (default)
 *   lg   — 40px, sign-in and setup screens
 *   area — multi-line text; set the height with rows or min-h-*
 *
 * Width is the caller's: add w-full, flex-1 or a fixed width.
 */
export const inputVariants = cva(
  [
    "rounded-md border border-border bg-background text-foreground",
    "placeholder:text-muted-foreground transition-colors",
    "focus-visible:outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/30",
    "disabled:cursor-not-allowed disabled:opacity-50",
  ],
  {
    variants: {
      size: {
        xs: "h-7 px-2 text-xs",
        sm: "h-8 px-2.5 text-xs",
        md: "h-9 px-3 text-sm",
        lg: "h-10 px-3 text-sm",
        area: "px-3 py-2 text-sm",
      },
    },
    defaultVariants: { size: "md" },
  },
);

export interface InputProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "size">,
    VariantProps<typeof inputVariants> {}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(({ className, size, ...props }, ref) => (
  <input ref={ref} className={cn(inputVariants({ size }), className)} {...props} />
));
Input.displayName = "Input";
