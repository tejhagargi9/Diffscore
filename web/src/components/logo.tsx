import { cn } from "@/lib/utils";

/**
 * The brand mark, from diffscore-brand/svg/mark.svg.
 *
 * A short grey bar (the baseline run), a taller accent bar (the new run), and a
 * dashed line across the top of the short one (the score being measured
 * against). A diff and a score in one shape.
 *
 * Drawn from theme tokens rather than the SVG's hard-coded hexes, so it swaps
 * #0E7C66 for #2BB894 on ink automatically — the README is explicit that the
 * light accent goes muddy on dark.
 *
 * Per the brand rules: the two bars are never the same colour, because the
 * contrast between them is the logo.
 */
export function Logo({
  className,
  dashed = true,
}: {
  className?: string;
  /** Below ~48px the dashed line stops reading. The kit drops it; so do we. */
  dashed?: boolean;
}) {
  return (
    <svg
      viewBox="0 0 120 120"
      role="img"
      aria-label="Diffscore"
      className={cn("size-6", className)}
    >
      <rect
        x="22"
        y="62"
        width="34"
        height="40"
        rx="8"
        fill="var(--unchanged)"
      />
      <rect x="64" y="18" width="34" height="84" rx="8" fill="var(--brand)" />
      {dashed ? (
        <line
          x1="12"
          y1="62"
          x2="108"
          y2="62"
          stroke="var(--gray-800)"
          strokeWidth="3.5"
          strokeDasharray="4 6"
          strokeLinecap="round"
        />
      ) : null}
    </svg>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "font-[family-name:var(--font-display)] text-[1.0625rem] font-semibold tracking-[-0.034em] text-foreground",
        className,
      )}
    >
      diffscore
    </span>
  );
}

/**
 * Mark plus wordmark, with the clear space the brand rules require:
 * equal to the width of the short bar (34/120 of the mark's width).
 */
export function Lockup({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-[0.45em]", className)}>
      <Logo className="size-7" />
      <Wordmark />
    </span>
  );
}
