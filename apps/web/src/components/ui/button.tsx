import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/* Touch sizes are 44px tall. From the sm breakpoint up they tighten to desktop sizes. */
const buttonVariants = cva(
  "inline-flex shrink-0 select-none items-center justify-center gap-2 whitespace-nowrap rounded-full text-[15px] font-semibold transition-[background-color,color,transform,opacity] duration-200 ease-[cubic-bezier(0.32,0.72,0,1)] active:scale-[0.96] active:opacity-80 disabled:pointer-events-none disabled:opacity-50 motion-reduce:active:scale-100",
  {
    variants: {
      variant: {
        default: "bg-accent text-onaccent hover:bg-accent-strong",
        outline: "bg-wash text-accent hover:bg-line",
        ghost: "text-ink-2 hover:bg-wash hover:text-ink",
        danger: "bg-wash text-out hover:bg-line",
      },
      size: {
        default: "h-11 px-5 sm:h-10 sm:px-[18px]",
        sm: "h-11 px-4 sm:h-8 sm:px-3.5 sm:text-[14px]",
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
