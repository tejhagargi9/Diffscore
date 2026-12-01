import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { DemoDiff, RecordedNote } from "@/components/app/demo-views";
import { Shell } from "@/components/primitives";
import { DEMO, demoDiff } from "@/lib/demo";

type Params = { params: Promise<{ pair: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return Object.keys(DEMO.diffs).map((pair) => ({ pair }));
}

function parse(pair: string) {
  const [a, b] = pair.split("-").map(Number);
  return { a, b, d: demoDiff(a, b) };
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { pair } = await params;
  const { a, b, d } = parse(pair);
  return {
    title: `Run #${a} → #${b} (demo)`,
    description: d ? `${d.headline}. A recorded Diffscore diff with a p-value.` : undefined,
  };
}

export default async function DemoDiffPage({ params }: Params) {
  const { pair } = await params;
  const { a, b, d } = parse(pair);
  if (!d) notFound();
  const scenario = DEMO.scenarios.find((s) => s.baseline === a && s.candidate === b);
  return (
    <Shell className="flex flex-col gap-8 py-12 sm:py-16">
      <header className="flex flex-col gap-3">
        <Link href="/demo" className="text-xs text-muted-foreground hover:text-foreground">
          ← Demo
        </Link>
        <RecordedNote />
        <h1 className="text-2xl font-semibold tracking-tight">
          {scenario ? scenario.title : <span className="font-mono">#{a} → #{b}</span>}
        </h1>
        <p className="text-sm text-muted-foreground">
          <span className="font-mono">#{a}</span> (baseline) →{" "}
          <span className="font-mono">#{b}</span> · {d.candidate.suite}
          {scenario ? <> · {scenario.lesson}</> : null}
        </p>
      </header>
      <DemoDiff d={d} />
    </Shell>
  );
}
