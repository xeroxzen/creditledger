import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/* Touch sizes are 44px tall. From the sm breakpoint up they tighten to desktop sizes. */
const buttonVariants = cva(
  "inline-flex shrink-0 select-none items-center justify-center gap-2 whitespace-nowrap rounded-control text-sm font-medium transition-[background-color,color,border-color,transform] duration-150 active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50 motion-reduce:active:scale-100",
  {
    variants: {
      variant: {
        default: "bg-accent text-onaccent hover:bg-accent-strong",
        outline: "bg-wash text-ink shadow-[inset_0_0_0_1px_var(--line-strong)] hover:bg-line",
        ghost: "text-ink-2 hover:bg-wash hover:text-ink",
        danger: "bg-wash text-out shadow-[inset_0_0_0_1px_var(--line-strong)] hover:bg-line",
      },
      size: {
        default: "h-11 px-4 sm:h-9 sm:px-3.5",
        sm: "h-11 px-3 sm:h-8 sm:px-2.5 sm:text-[13px]",
        icon: "h-11 w-11 sm:h-9 sm:w-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  ),
);
Button.displayName = "Button";
