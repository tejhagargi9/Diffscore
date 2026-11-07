import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/* ── Layout ───────────────────────────────────────────────────────────────── */

/** Wide shell. 1152px, 24px gutters that also clear a phone side bar. */
export function Shell({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn("mx-auto w-full max-w-6xl", className)}
      style={{
        paddingLeft: "max(1.5rem, env(safe-area-inset-left, 0px))",
        paddingRight: "max(1.5rem, env(safe-area-inset-right, 0px))",
      }}
    >
      {children}
    </div>
  );
}

/** Narrow measure for running text. Stays ~65 characters however wide the shell. */
export function Prose({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("max-w-[38rem]", className)}>{children}</div>
  );
}

export function Section({
  id,
  className,
  children,
  bleed,
}: {
  id?: string;
  className?: string;
  children: ReactNode;
  bleed?: "canvas" | "none";
}) {
  return (
    <section
      id={id}
      className={cn(
        "scroll-mt-24 border-t border-border py-20 sm:py-28",
        bleed === "canvas" && "bg-canvas",
        className,
      )}
    >
      {children}
    </section>
  );
}

/* ── Type ─────────────────────────────────────────────────────────────────── */

export function Eyebrow({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <p className={cn("eyebrow text-subtle-foreground", className)}>
      {children}
    </p>
  );
}

export function SectionHeading({
  eyebrow,
  title,
  lede,
  className,
}: {
  eyebrow: string;
  title: ReactNode;
  lede?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className="text-3xl font-semibold tracking-tight lg:text-4xl">
        {title}
      </h2>
      {lede ? (
        <Prose>
          <p className="mt-1 text-[1.0625rem] leading-relaxed text-muted-foreground">
            {lede}
          </p>
        </Prose>
      ) : null}
    </div>
  );
}

/**
 * Per-word blur reveal, as on brainstack.space.
 * The full sentence sits on aria-label and every word is aria-hidden, so a
 * screen reader gets one clean string instead of 7 fragments.
 */
export function WordReveal({
  text,
  className,
  delay = 0,
  step = 0.055,
}: {
  text: string;
  className?: string;
  delay?: number;
  step?: number;
}) {
  const words = text.split(" ");
  return (
    <span aria-label={text} className={className}>
      {words.map((word, i) => (
        <span
          key={`${word}-${i}`}
          aria-hidden="true"
          className="word-in"
          style={{ animationDelay: `${delay + i * step}s` }}
        >
          {word}
          {i < words.length - 1 ? " " : ""}
        </span>
      ))}
    </span>
  );
}

/* ── Data display ─────────────────────────────────────────────────────────── */

/** Hairline tile strip: gap-px over --grid-line, no border maths. */
export function TileStrip({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "hairline-grid grid overflow-hidden rounded-xl",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function Tile({
  label,
  value,
  sub,
  tone = "default",
}: {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  tone?: "default" | "improved" | "regressed" | "untrusted";
}) {
  const valueTone = {
    default: "text-foreground",
    improved: "text-improved-text",
    regressed: "text-regressed-text",
    untrusted: "text-untrusted-text",
  }[tone];

  return (
    <div className="flex min-w-0 flex-col gap-1.5 bg-card px-4 py-3.5">
      <span className="eyebrow text-subtle-foreground">{label}</span>
      <span
        className={cn(
          "tnum font-mono text-xl font-medium tracking-tight",
          valueTone,
        )}
      >
        {value}
      </span>
      {sub ? (
        <span className="tnum text-xs text-muted-foreground">{sub}</span>
      ) : null}
    </div>
  );
}

/** Tinted bg + one-step-darker border + two-steps-darker text. */
export function VerdictBadge({
  verdict,
  children,
}: {
  verdict: "improved" | "regressed" | "unchanged" | "untrusted";
  children?: ReactNode;
}) {
  const styles = {
    improved:
      "bg-improved-soft text-improved-text ring-1 ring-improved/25",
    regressed:
      "bg-regressed-soft text-regressed-text ring-1 ring-regressed/25",
    unchanged: "bg-muted text-muted-foreground ring-1 ring-border-strong/40",
    untrusted:
      "bg-untrusted-soft text-untrusted-text ring-1 ring-untrusted/25",
  }[verdict];

  return (
    <span
      className={cn(
        "eyebrow inline-flex items-center gap-1.5 rounded-full px-2.5 py-1",
        styles,
      )}
    >
      {children ?? verdict}
    </span>
  );
}

/** A flag that the figures on screen are not measured yet. */
export function SampleFlag({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "eyebrow inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-subtle-foreground ring-1 ring-border",
        className,
      )}
    >
      <span className="size-1 rounded-full bg-untrusted" aria-hidden />
      Sample data
    </span>
  );
}
