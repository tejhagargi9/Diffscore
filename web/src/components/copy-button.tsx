"use client";

import { Check, Copy } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export function CopyButton({
  value,
  label = "Copy",
  className,
}: {
  value: string;
  label?: string;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const copy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard refused. Leave the text selectable and say nothing false.
      setCopied(false);
    }
  }, [value]);

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={copied ? "Copied" : label}
      className={cn(
        "flex size-7 shrink-0 items-center justify-center rounded-md text-subtle-foreground",
        "transition-colors duration-150 hover:bg-muted hover:text-foreground",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
        className,
      )}
    >
      {copied ? (
        <Check className="size-3.5 text-improved" strokeWidth={2.5} aria-hidden />
      ) : (
        <Copy className="size-3.5" strokeWidth={2} aria-hidden />
      )}
    </button>
  );
}

/** A single-line command with its own copy affordance. */
export function CommandLine({
  command,
  className,
}: {
  command: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "hairline flex min-w-0 items-center gap-2 rounded-md bg-card px-3 py-2",
        className,
      )}
    >
      <span className="select-none font-mono text-xs text-subtle-foreground" aria-hidden>
        $
      </span>
      <code className="min-w-0 flex-1 truncate font-mono text-[0.8125rem] text-foreground">
        {command}
      </code>
      <CopyButton value={command} label={`Copy: ${command}`} />
    </div>
  );
}
