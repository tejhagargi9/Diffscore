"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Logo, Wordmark } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { Shell } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { SITE } from "@/lib/site";

const NAV = [
  { href: "#how", label: "How it works" },
  { href: "#verdict", label: "The verdict" },
  { href: "#judge", label: "The judge" },
  { href: "#install", label: "Install" },
];

const APP_NAV = [
  { href: "/docs", label: "Docs" },
  { href: "/demo", label: "Demo" },
  { href: "/runs", label: "Runs" },
  { href: "/#how", label: "How it works" },
  { href: "/#judge", label: "The judge" },
];

export const GITHUB_URL = SITE.repo;

/**
 * `site` is the landing page (in-page anchors); `app` is the runs screens,
 * where every link is a real route.
 */
export function SiteHeader({ variant = "site" }: { variant?: "site" | "app" }) {
  const nav = variant === "app" ? APP_NAV : NAV;
  // The border starts transparent and appears on scroll, as on brainstack.
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={cn(
        "sticky z-40 border-b backdrop-blur-md transition-all duration-300",
        scrolled
          ? "border-border bg-background/75"
          : "border-transparent bg-background/55",
      )}
      style={{ top: "env(safe-area-inset-top, 0px)" }}
    >
      <Shell className="flex h-16 items-center justify-between gap-4">
        <a
          href={variant === "app" ? "/" : "#main"}
          className="inline-flex items-center gap-2.5 rounded-md transition-opacity duration-150 hover:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
        >
          <Logo className="size-7" dashed={false} />
          <Wordmark />
        </a>

        <nav className="hidden items-center gap-1 lg:flex" aria-label="Sections">
          {nav.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="group relative flex items-center rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors duration-150 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              {item.label}
              <span
                aria-hidden
                className="absolute inset-x-3 -bottom-px h-px origin-left scale-x-0 bg-foreground transition-transform duration-300 group-hover:scale-x-100"
              />
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
            <a href={GITHUB_URL} target="_blank" rel="noreferrer noopener">
              GitHub
            </a>
          </Button>
          {variant === "app" ? null : (
            <>
              <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
                <Link href="/docs">Docs</Link>
              </Button>
              <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
                <Link href="/demo">Demo</Link>
              </Button>
            </>
          )}
          <Button asChild size="sm">
            <Link href="/docs/quickstart">Get started</Link>
          </Button>
        </div>
      </Shell>
    </header>
  );
}
