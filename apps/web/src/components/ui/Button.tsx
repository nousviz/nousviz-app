import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/**
 * The app's one button. Three everyday styles plus danger:
 *   primary   — the page's main action (one per view)
 *   secondary — every other action
 *   ghost     — quiet actions inside rows and toolbars
 *   danger    — destructive actions (uninstall, delete)
 *
 * For a link that should look like a button, use buttonVariants on the
 * <Link>: className={buttonVariants({ variant: "secondary", size: "sm" })}.
 */
export const buttonVariants = cva(
  [
    "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-md font-medium",
    "transition-colors select-none",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
    "disabled:pointer-events-none disabled:opacity-50",
    "[&_svg]:shrink-0",
  ],
  {
    variants: {
      variant: {
        primary: "bg-primary text-primary-foreground hover:bg-primary/90 shadow-sm",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/70 hover:text-foreground border border-border",
        ghost: "text-muted-foreground hover:text-foreground hover:bg-secondary/70",
        danger: "text-danger-foreground bg-danger/10 hover:bg-danger/20 border border-danger/20",
      },
      size: {
        sm: "h-8 px-3 text-xs [&_svg]:w-3.5 [&_svg]:h-3.5",
        md: "h-9 px-4 text-sm [&_svg]:w-4 [&_svg]:h-4",
        lg: "h-10 px-5 text-sm [&_svg]:w-4 [&_svg]:h-4",
        icon: "h-8 w-8 [&_svg]:w-3.5 [&_svg]:h-3.5",
      },
    },
    defaultVariants: { variant: "secondary", size: "md" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = "button", ...props }, ref) => (
    <button ref={ref} type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />
  ),
);
Button.displayName = "Button";
