/**
 * Building blocks for the developer docs. Server components except where a
 * copy button is needed. Every heading gets an id so sections can be linked.
 */
import { AlertTriangle, ArrowLeft, ArrowRight, Info, Lightbulb } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { CopyButton } from "@/components/copy-button";
import { docBySlug, docHref, neighbours } from "@/lib/docs-nav";
import { cn } from "@/lib/utils";

export const slugify = (text: string) =>
  text
    .toLowerCase()
    .replace(/[`'"’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

/** Page frame: title and lede from the nav, the body, then prev/next. */
export function DocPage({ slug, children }: { slug: string; children: ReactNode }) {
  const page = docBySlug(slug);
  const { prev, next } = neighbours(slug);
  return (
    <article className="min-w-0 flex-1 pb-16">
      <header className="mb-8 flex flex-col gap-3 border-b border-border pb-8">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{page.title}</h1>
        <p className="max-w-[44rem] text-[1.0625rem] leading-relaxed text-muted-foreground">
          {page.description}
        </p>
      </header>
      <div className="flex max-w-[48rem] flex-col gap-5">{children}</div>
      <nav
        aria-label="Previous and next pages"
        className="mt-14 grid max-w-[48rem] gap-3 border-t border-border pt-8 sm:grid-cols-2"
      >
        {prev ? (
          <Link
            href={docHref(prev.slug)}
            className="hairline-md flex flex-col gap-1 rounded-lg bg-card px-4 py-3 hover:bg-canvas"
          >
            <span className="flex items-center gap-1 text-xs text-subtle-foreground">
              <ArrowLeft className="size-3" aria-hidden /> Previous
            </span>
            <span className="text-sm font-medium">{prev.title}</span>
          </Link>
        ) : (
          <span />
        )}
        {next ? (
          <Link
            href={docHref(next.slug)}
            className="hairline-md flex flex-col items-end gap-1 rounded-lg bg-card px-4 py-3 text-right hover:bg-canvas"
          >
            <span className="flex items-center gap-1 text-xs text-subtle-foreground">
              Next <ArrowRight className="size-3" aria-hidden />
            </span>
            <span className="text-sm font-medium">{next.title}</span>
          </Link>
        ) : null}
      </nav>
    </article>
  );
}

export function H2({ children, id }: { children: ReactNode; id?: string }) {
  const anchor = id ?? (typeof children === "string" ? slugify(children) : undefined);
  return (
    <h2 id={anchor} className="group mt-8 scroll-mt-24 text-2xl font-semibold tracking-tight">
      {children}
      {anchor ? (
        <a
          href={`#${anchor}`}
          className="ml-2 text-subtle-foreground opacity-0 transition-opacity group-hover:opacity-100"
          aria-label="Link to this section"
        >
          #
        </a>
      ) : null}
    </h2>
  );
}

export function H3({ children, id }: { children: ReactNode; id?: string }) {
  const anchor = id ?? (typeof children === "string" ? slugify(children) : undefined);
  return (
    <h3 id={anchor} className="mt-4 scroll-mt-24 text-lg font-semibold tracking-tight">
      {children}
    </h3>
  );
}

export function P({ children }: { children: ReactNode }) {
  return <p className="text-[0.9375rem] leading-7 text-muted-foreground">{children}</p>;
}

export function UL({ children }: { children: ReactNode }) {
  return (
    <ul className="ml-5 flex list-disc flex-col gap-1.5 text-[0.9375rem] leading-7 text-muted-foreground marker:text-subtle-foreground">
      {children}
    </ul>
  );
}

export function OL({ children }: { children: ReactNode }) {
  return (
    <ol className="ml-5 flex list-decimal flex-col gap-1.5 text-[0.9375rem] leading-7 text-muted-foreground marker:text-subtle-foreground">
      {children}
    </ol>
  );
}

/** Inline code. */
export function C({ children }: { children: ReactNode }) {
  return (
    <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[0.8125rem] text-foreground">
      {children}
    </code>
  );
}

export function B({ children }: { children: ReactNode }) {
  return <strong className="font-semibold text-foreground">{children}</strong>;
}

export function A({ href, children }: { href: string; children: ReactNode }) {
  const external = href.startsWith("http");
  return external ? (
    <a href={href} target="_blank" rel="noreferrer noopener" className="font-medium text-foreground underline underline-offset-2 hover:opacity-80">
      {children}
    </a>
  ) : (
    <Link href={href} className="font-medium text-foreground underline underline-offset-2 hover:opacity-80">
      {children}
    </Link>
  );
}

/** A code block with a copy button. `title` is a filename or "terminal". */
export function Code({
  children,
  title,
  lang,
}: {
  children: string;
  title?: string;
  lang?: string;
}) {
  const text = children.replace(/^\n/, "").replace(/\s+$/, "");
  // Copy commands without their "$ " prompts or trailing comments.
  const copyable = text
    .split("\n")
    .map((l) => l.replace(/^\$ /, ""))
    .join("\n");
  return (
    <div className="hairline-md overflow-hidden rounded-lg bg-card">
      <div className="flex items-center justify-between gap-2 border-b border-border px-3 py-1.5">
        <span className="font-mono text-xs text-subtle-foreground">{title ?? lang ?? ""}</span>
        <CopyButton value={copyable} />
      </div>
      <pre className="overflow-x-auto px-4 py-3 font-mono text-[0.8125rem] leading-6 text-foreground">
        <code>{text}</code>
      </pre>
    </div>
  );
}

export function Callout({
  tone = "info",
  title,
  children,
}: {
  tone?: "info" | "tip" | "warn";
  title?: string;
  children: ReactNode;
}) {
  const style = {
    info: { Icon: Info, cls: "bg-muted/60", icon: "text-muted-foreground" },
    tip: { Icon: Lightbulb, cls: "bg-improved-soft/50", icon: "text-improved-text" },
    warn: { Icon: AlertTriangle, cls: "bg-untrusted-soft/60", icon: "text-untrusted-text" },
  }[tone];
  return (
    <div className={cn("hairline-md flex gap-3 rounded-lg px-4 py-3", style.cls)}>
      <style.Icon className={cn("mt-1 size-4 shrink-0", style.icon)} aria-hidden />
      <div className="flex min-w-0 flex-col gap-1 text-[0.9375rem] leading-7 text-muted-foreground">
        {title ? <p className="font-semibold text-foreground">{title}</p> : null}
        {/* One block, so text and inline code in a sentence stay on the same line. */}
        <div>{children}</div>
      </div>
    </div>
  );
}

/** A simple table. Rows are arrays of cells; the first row is the header. */
export function Table({ head, rows }: { head: ReactNode[]; rows: ReactNode[][] }) {
  return (
    <div className="hairline-md overflow-x-auto rounded-lg">
      <table className="w-full min-w-[34rem] border-collapse text-left text-sm">
        <thead className="bg-muted/50">
          <tr>
            {head.map((h, i) => (
              <th key={i} scope="col" className="eyebrow px-3 py-2.5 font-semibold text-subtle-foreground">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, r) => (
            <tr key={r} className="border-t border-border align-top">
              {row.map((cell, c) => (
                <td key={c} className="px-3 py-2.5 leading-6 text-muted-foreground">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Cards linking to other doc pages. */
export function CardLinks({ items }: { items: { href: string; title: string; text: string }[] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {items.map((i) => (
        <Link
          key={i.href}
          href={i.href}
          className="hairline-md flex flex-col gap-1 rounded-lg bg-card px-4 py-3 hover:bg-canvas"
        >
          <span className="flex items-center gap-1 text-sm font-semibold text-foreground">
            {i.title} <ArrowRight className="size-3" aria-hidden />
          </span>
          <span className="text-sm leading-6 text-muted-foreground">{i.text}</span>
        </Link>
      ))}
    </div>
  );
}
