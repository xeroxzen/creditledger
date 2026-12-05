import { cn } from "@/lib/utils";

/**
 * An iPhone drawn in CSS: titanium edge, Dynamic Island, status bar and home indicator.
 * No Apple artwork is used. Children fill the screen between the status bar and the
 * home indicator.
 */
export function IPhone({
  children,
  className,
  screenClassName,
  ...rest
}: React.HTMLAttributes<HTMLElement> & { screenClassName?: string }) {
  return (
    <section
      className={cn(
        "ios relative flex min-h-0 flex-col rounded-[56px] bg-[#1d1d1f] p-[11px]",
        "shadow-[inset_0_0_0_1.5px_#48484a,0_0_0_1px_#0c0c0d,0_50px_80px_-40px_rgba(0,0,0,0.5)]",
        className,
      )}
      {...rest}
    >
      <div
        className={cn(
          "relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-[45px] bg-chat-wall",
          screenClassName,
        )}
      >
        <StatusBar />
        {children}
        <div aria-hidden="true" className="pointer-events-none flex h-[22px] shrink-0 items-center justify-center">
          <span className="h-[5px] w-[124px] rounded-full bg-black/85" />
        </div>
      </div>
    </section>
  );
}

function StatusBar() {
  return (
    <div
      aria-hidden="true"
      className="material relative z-10 flex h-[50px] shrink-0 items-center justify-between px-8 pt-1 text-[15px] font-semibold text-black"
      style={{ background: "var(--chat-bar)" }}
    >
      <span className="w-14 tabular-nums">9:41</span>
      <span className="absolute left-1/2 top-[11px] h-[30px] w-[104px] -translate-x-1/2 rounded-full bg-black" />
      <span className="flex w-14 items-center justify-end gap-[5px]">
        <svg width="18" height="12" viewBox="0 0 18 12" fill="currentColor">
          <rect x="0" y="8" width="3" height="4" rx="0.8" />
          <rect x="5" y="5.5" width="3" height="6.5" rx="0.8" />
          <rect x="10" y="3" width="3" height="9" rx="0.8" />
          <rect x="15" y="0" width="3" height="12" rx="0.8" />
        </svg>
        <svg width="26" height="12" viewBox="0 0 26 12" fill="none">
          <rect x="0.5" y="0.5" width="22" height="11" rx="3.4" stroke="currentColor" opacity="0.4" />
          <rect x="2" y="2" width="19" height="8" rx="2" fill="currentColor" />
          <path d="M24 4v4c.8-.3 1.4-1.1 1.4-2S24.800 4.300 24 4Z" fill="currentColor" opacity="0.45" />
        </svg>
      </span>
    </div>
  );
}
