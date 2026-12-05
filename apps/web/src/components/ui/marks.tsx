import { cn } from "@/lib/utils";

/**
 * A three by three grid of squares that light in turn. Shown inside a button
 * while it works, beside the label, so the button never changes its words.
 */
export function PixelLoader({ className }: { className?: string }) {
  return (
    <span aria-hidden="true" className={cn("grid h-4 w-4 grid-cols-3 gap-[2px]", className)}>
      {Array.from({ length: 9 }, (_, i) => (
        <span
          key={i}
          className="rounded-[1px] bg-current motion-safe:animate-[pixel_900ms_ease-in-out_infinite]"
          style={{ animationDelay: `${((i % 3) + Math.floor(i / 3)) * 90}ms` }}
        />
      ))}
    </span>
  );
}

/**
 * A ruled ledger page with its first line written in. Original line drawing
 * for empty and error states, drawn from the same hairlines and inks as the
 * rest of the product.
 */
export function LedgerSpot({ quiet = false, className }: { quiet?: boolean; className?: string }) {
  return (
    <svg
      width="132"
      height="96"
      viewBox="0 0 132 96"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <rect x="6.5" y="6.5" width="119" height="83" rx="7.5" fill="var(--surface)" stroke="var(--line-strong)" />
      <path d="M34.5 7v82M92.5 7v82" stroke="var(--line)" />
      {[24, 38, 52, 66, 80].map((y) => (
        <path key={y} d={`M7 ${y}.5h118`} stroke="var(--line)" />
      ))}
      <path d="M14 16h12M42 16h20M100 16h16" stroke="var(--ink-3)" strokeWidth="2" strokeLinecap="round" />
      {!quiet && (
        <>
          <path d="M14 31h10M42 31h34" stroke="var(--ink)" strokeWidth="2" strokeLinecap="round" />
          <path d="M100 31h16" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" />
          <circle cx="121" cy="31" r="0" />
        </>
      )}
      {quiet && (
        <path
          d="M14 31h10M42 31h34M100 31h16"
          stroke="var(--line-strong)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeDasharray="1 5"
        />
      )}
    </svg>
  );
}
