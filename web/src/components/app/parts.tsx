"use client";

import { Minus, ShieldAlert, ShieldCheck, TrendingDown, TrendingUp } from "lucide-react";
import type { ReactNode } from "react";
import { VerdictBadge } from "@/components/primitives";
import {
  formatP,
  type Calibration,
  type Change,
  type Diff,
  type Outcome,
  type RunStatus,
} from "@/lib/api";
import { cn } from "@/lib/utils";

/* ── The verdict: always the headline, never the counts ─────────────────── */

export function VerdictBanner({ diff, compact = false }: { diff: Diff; compact?: boolean }) {
  const tone = {
    regression: {
      wrap: "bg-regressed-soft/60",
      icon: "bg-regressed/12 text-regressed",
      text: "text-regressed-text",
      Icon: TrendingDown,
    },
    improvement: {
      wrap: "bg-improved-soft/60",
      icon: "bg-improved/12 text-improved",
      text: "text-improved-text",
      Icon: TrendingUp,
    },
    no_change: {
      wrap: "bg-muted/60",
      icon: "bg-muted text-muted-foreground",
      text: "text-foreground",
      Icon: Minus,
    },
    nothing_to_compare: {
      wrap: "bg-muted/60",
      icon: "bg-muted text-muted-foreground",
      text: "text-foreground",
      Icon: Minus,
    },
  }[diff.verdict];
  const paired = diff.regressed + diff.improved + diff.unchanged;
  const [words] = diff.headline.split(" (");
  const sentence = words.charAt(0).toUpperCase() + words.slice(1);

  return (
    <div className={cn("flex items-start gap-3 px-4 py-4 sm:px-5", tone.wrap)}>
      <span
        className={cn("mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md", tone.icon)}
      >
        <tone.Icon className="size-4" strokeWidth={2.25} aria-hidden />
      </span>
      <div className="min-w-0">
        <p className={cn("text-[0.9375rem] font-semibold tracking-tight", tone.text)}>
          {sentence}
          {diff.verdict !== "nothing_to_compare" ? (
            <span className="tnum ml-2 font-mono text-sm font-medium">{formatP(diff.p_value)}</span>
          ) : null}
        </p>
        {compact ? null : (
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
            {diff.method} over {paired} paired cases, alpha {diff.alpha}.{" "}
            {diff.exit_code === 1 ? (
              <>
                Exits <code className="font-mono text-foreground">1</code>, so CI fails.
              </>
            ) : (
              <>
                Exits <code className="font-mono text-foreground">0</code>.
              </>
            )}
          </p>
        )}
        {diff.too_small_note ? (
          <p className="mt-1.5 text-xs leading-relaxed text-untrusted-text">
            {diff.too_small_note}
          </p>
        ) : null}
      </div>
    </div>
  );
}

/* ── Badges ─────────────────────────────────────────────────────────────── */

export function StatusBadge({ status }: { status: RunStatus }) {
  const map: Record<RunStatus, "improved" | "regressed" | "unchanged" | "untrusted"> = {
    completed: "improved",
    failed: "regressed",
    running: "untrusted",
    pending: "untrusted",
    cancelled: "unchanged",
  };
  return (
    <VerdictBadge verdict={map[status]}>
      {status === "running" ? (
        <span className="size-1.5 animate-pulse rounded-full bg-current" aria-hidden />
      ) : null}
      {status}
    </VerdictBadge>
  );
}

export function OutcomeBadge({ outcome }: { outcome: Outcome }) {
  const map = {
    pass: "improved",
    fail: "regressed",
    error: "untrusted",
    ungraded: "unchanged",
  } as const;
  return <VerdictBadge verdict={map[outcome]}>{outcome}</VerdictBadge>;
}

export function ChangeBadge({ change }: { change: Change }) {
  const map = {
    regressed: "regressed",
    improved: "improved",
    unchanged: "unchanged",
    new: "unchanged",
    removed: "unchanged",
    excluded: "untrusted",
  } as const;
  return <VerdictBadge verdict={map[change]}>{change}</VerdictBadge>;
}

export function ProgressBar({ done, total }: { done: number; total: number }) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  return (
    <div className="flex items-center gap-3">
      <div
        className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-valuenow={done}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-label="Cases finished"
      >
        <div
          className="h-full rounded-full bg-foreground transition-[width] duration-500"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="tnum font-mono text-xs text-muted-foreground">
        {done}/{total}
      </span>
    </div>
  );
}

/* ── The judge trust card: kappa beside every judge verdict ─────────────── */

export function JudgeTrust({ grader, calibration }: { grader: string; calibration?: Calibration }) {
  if (!calibration || calibration.kappa === null) {
    return (
      <div className="hairline-md flex items-start gap-3 rounded-lg bg-untrusted-soft/50 px-4 py-3">
        <ShieldAlert className="mt-0.5 size-4 shrink-0 text-untrusted-text" aria-hidden />
        <div className="text-xs leading-relaxed">
          <p className="font-semibold text-untrusted-text">
            <span className="font-mono">{grader}</span> is not calibrated
          </p>
          <p className="mt-0.5 text-muted-foreground">
            Its verdicts are unverified until you label outputs and run{" "}
            <code className="font-mono text-foreground">diffscore calibrate</code>. Treat them as
            a hint, not a result.
          </p>
        </div>
      </div>
    );
  }
  const c = calibration;
  const ok = c.trustworthy;
  const pos =
    c.position_pairs && c.position_consistent !== null
      ? `${c.position_consistent}/${c.position_pairs}`
      : "n/a";
  const variance =
    c.variance_cases && c.variance_flipped !== null
      ? `${c.variance_flipped}/${c.variance_cases} flipped`
      : "n/a";
  return (
    <div
      className={cn(
        "hairline-md rounded-lg px-4 py-3",
        ok ? "bg-improved-soft/40" : "bg-regressed-soft/40",
      )}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {ok ? (
          <ShieldCheck className="size-4 text-improved-text" aria-hidden />
        ) : (
          <ShieldAlert className="size-4 text-regressed-text" aria-hidden />
        )}
        <span className="font-mono text-xs text-foreground">{grader}</span>
        <span
          className={cn(
            "tnum font-mono text-sm font-semibold",
            ok ? "text-improved-text" : "text-regressed-text",
          )}
        >
          κ {c.kappa?.toFixed(2)}
        </span>
        <span className="text-xs text-muted-foreground">
          {ok ? "agrees with your labels" : "below 0.6: close to guessing"} · {c.labels} labels ·{" "}
          {Math.round(c.agreement * 100)}% raw agreement
        </span>
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-4">
        <Stat label="Verbosity r" value={c.verbosity_r === null ? "n/a" : c.verbosity_r.toFixed(2)} flag={c.verbosity_r !== null && c.verbosity_r > 0.3} />
        <Stat label="Self-preference" value={c.self_preference_ok ? "blocked" : "risk"} flag={!c.self_preference_ok} />
        <Stat label="Position" value={pos} flag={!!c.position_pairs && (c.position_consistent ?? 0) / c.position_pairs < 0.8} />
        <Stat label="Variance" value={variance} flag={!!c.variance_cases && (c.variance_flipped ?? 0) / c.variance_cases > 0.1} />
      </dl>
    </div>
  );
}

function Stat({ label, value, flag }: { label: string; value: ReactNode; flag?: boolean }) {
  return (
    <div className="flex flex-col">
      <dt className="eyebrow text-subtle-foreground">{label}</dt>
      <dd className={cn("tnum font-mono", flag ? "text-regressed-text" : "text-foreground")}>
        {value}
      </dd>
    </div>
  );
}

/* ── Messages ───────────────────────────────────────────────────────────── */

export function Notice({
  tone = "muted",
  children,
}: {
  tone?: "muted" | "error";
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "hairline-md rounded-lg px-4 py-3 text-sm",
        tone === "error" ? "bg-regressed-soft/50 text-regressed-text" : "bg-muted/50 text-muted-foreground",
      )}
    >
      {children}
    </div>
  );
}
