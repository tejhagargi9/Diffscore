import type { ReactNode } from "react";
import { Eyebrow, Prose, Shell } from "@/components/primitives";

/**
 * Shared furniture for /privacy and /terms.
 *
 * There is no @tailwindcss/typography in this project, so the running-text
 * styles are explicit rather than inherited from a prose class.
 */
export function LegalPage({
  title,
  updated,
  lede,
  children,
}: {
  title: string;
  /** ISO date; rendered long-form and exposed to machines via <time>. */
  updated: string;
  lede?: ReactNode;
  children: ReactNode;
}) {
  const updatedLabel = new Date(updated).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

  return (
    <Shell className="py-16 sm:py-24">
      <header className="flex flex-col gap-3">
        <Eyebrow>Legal</Eyebrow>
        <h1 className="text-[2.1rem] font-semibold leading-[1.1] tracking-tight sm:text-4xl">
          {title}
        </h1>
        <p className="text-sm text-subtle-foreground">
          Last updated <time dateTime={updated}>{updatedLabel}</time>
        </p>
        {lede ? (
          <Prose className="mt-2">
            <p className="text-[1.0625rem] leading-relaxed text-muted-foreground">
              {lede}
            </p>
          </Prose>
        ) : null}
      </header>

      <Prose className="mt-12 flex flex-col gap-10">{children}</Prose>
    </Shell>
  );
}

export function LegalSection({
  heading,
  children,
}: {
  heading: string;
  children: ReactNode;
}) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-semibold tracking-tight">{heading}</h2>
      <div className="flex flex-col gap-3 text-[0.9375rem] leading-relaxed text-muted-foreground">
        {children}
      </div>
    </section>
  );
}

export function LegalList({ items }: { items: ReactNode[] }) {
  return (
    <ul className="flex flex-col gap-2 pl-5">
      {items.map((item, i) => (
        <li key={i} className="list-disc marker:text-border-strong">
          {item}
        </li>
      ))}
    </ul>
  );
}
