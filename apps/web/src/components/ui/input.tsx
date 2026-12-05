import * as React from "react";
import { cn } from "@/lib/utils";

/* 16px text below the sm breakpoint so iOS does not zoom the page on focus. */
export const fieldClass =
  "h-11 w-full min-w-0 rounded-control bg-wash px-3 shadow-[inset_0_0_0_1px_var(--line-strong)] text-base text-ink placeholder:text-ink-3 disabled:cursor-not-allowed disabled:opacity-60 sm:h-9 sm:text-sm";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input ref={ref} className={cn(fieldClass, className)} {...props} />
));
Input.displayName = "Input";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, ...props }, ref) => (
  <select ref={ref} className={cn(fieldClass, "pr-8", className)} {...props} />
));
Select.displayName = "Select";
