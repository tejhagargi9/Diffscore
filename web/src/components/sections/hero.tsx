import { ArrowRight } from "lucide-react";
import { CommandLine } from "@/components/copy-button";
import { GitHubIcon } from "@/components/icons";
import { Eyebrow, Shell, WordReveal } from "@/components/primitives";
import { GITHUB_URL } from "@/components/site-header";
import { Button } from "@/components/ui/button";
import { RunDiff } from "@/components/sections/run-diff";

const TRUST = [
  "MIT licensed",
  "Bring your own key",
  "Runs in CI",
  "Caches every call",
];

export function Hero() {
  return (
    <section className="relative overflow-hidden pb-16 pt-16 sm:pb-24 sm:pt-24">
      {/* Faint dot field, masked out before it reaches the content. */}
      <div
        aria-hidden
        className="dot-grid pointer-events-none absolute inset-x-0 top-0 h-80 opacity-60 [mask-image:linear-gradient(to_bottom,black,transparent)]"
      />

      <Shell className="relative">
        <div className="flex flex-col items-start gap-5">
          <div className="rise-in flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="hairline inline-flex items-center gap-2 rounded-full bg-card px-3 py-1">
              <span
                className="size-1.5 rounded-full bg-improved"
                aria-hidden
              />
              <span className="eyebrow text-muted-foreground">
                Open source · v0 in progress
              </span>
            </span>
            <Eyebrow>Pre-deploy eval harness</Eyebrow>
          </div>

          <h1 className="max-w-[20ch] text-[2.6rem] font-semibold leading-[1.08] tracking-tight sm:text-5xl lg:text-[3.5rem]">
            <WordReveal text="Your prompt changed." />{" "}
            <span className="text-muted-foreground">
              <WordReveal text="Did it get better?" delay={0.22} />
            </span>
          </h1>

          <div
            className="rise-in max-w-[42rem]"
            style={{ animationDelay: "0.42s" }}
          >
            <p className="text-[1.0625rem] leading-relaxed text-muted-foreground sm:text-lg">
              Diffscore runs your suite before and after the change, then tells
              you whether the difference is real — a paired significance test
              instead of a pass count, and a judge calibrated against labels you
              wrote yourself.
            </p>
          </div>

          <div
            className="rise-in flex w-full flex-col gap-4 pt-2 sm:w-auto sm:flex-row sm:items-center"
            style={{ animationDelay: "0.52s" }}
          >
            <Button asChild size="lg" className="group h-11">
              <a href="#install">
                Get started
                <ArrowRight
                  className="ml-0.5 size-4 transition-transform duration-300 group-hover:translate-x-0.5"
                  aria-hidden
                />
              </a>
            </Button>
            <Button asChild size="lg" variant="outline" className="h-11">
              <a href={GITHUB_URL} target="_blank" rel="noreferrer noopener">
                <GitHubIcon className="size-4" />
                View source
              </a>
            </Button>
          </div>

          <div
            className="rise-in w-full max-w-md pt-1"
            style={{ animationDelay: "0.6s" }}
          >
            <CommandLine command="pip install diffscore" />
          </div>

          <ul
            className="rise-in flex flex-wrap items-center gap-x-4 gap-y-2 pt-1"
            style={{ animationDelay: "0.68s" }}
          >
            {TRUST.map((item, i) => (
              <li
                key={item}
                className="flex items-center gap-4 text-xs text-muted-foreground"
              >
                {i > 0 ? (
                  <span
                    className="size-1 rounded-full bg-border-strong"
                    aria-hidden
                  />
                ) : null}
                {item}
              </li>
            ))}
          </ul>
        </div>

        <div className="rise-in mt-14 sm:mt-20" style={{ animationDelay: "0.8s" }}>
          <RunDiff />
        </div>
      </Shell>
    </section>
  );
}
