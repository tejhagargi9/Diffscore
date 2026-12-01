"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DOCS, docHref } from "@/lib/docs-nav";
import { cn } from "@/lib/utils";

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  return (
    <nav aria-label="Documentation" className="flex flex-col gap-6">
      {DOCS.map((section) => (
        <div key={section.title} className="flex flex-col gap-1.5">
          <p className="eyebrow px-2 text-subtle-foreground">{section.title}</p>
          <ul className="flex flex-col">
            {section.pages.map((p) => {
              const href = docHref(p.slug);
              const active = path === href;
              return (
                <li key={href}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "block rounded-md px-2 py-1.5 text-sm transition-colors",
                      active
                        ? "bg-muted font-medium text-foreground"
                        : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
                    )}
                  >
                    {p.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/** Sticky on wide screens; a collapsible menu on phones. */
export function DocsSidebar() {
  return (
    <>
      <aside className="sticky top-24 hidden max-h-[calc(100vh-7rem)] w-56 shrink-0 overflow-y-auto pb-8 lg:block">
        <Nav />
      </aside>
      <details className="hairline-md group mb-6 rounded-lg bg-card lg:hidden">
        <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3 text-sm font-medium">
          Documentation menu
          <span className="text-subtle-foreground transition-transform group-open:rotate-180" aria-hidden>
            ▾
          </span>
        </summary>
        <div className="border-t border-border px-2 py-4">
          <Nav />
        </div>
      </details>
    </>
  );
}
