import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DemoRun } from "@/components/app/demo-views";
import { demoDiffForRun, demoRun, demoRunIds, demoSuite } from "@/lib/demo";

type Params = { params: Promise<{ id: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return demoRunIds().map((id) => ({ id: String(id) }));
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { id } = await params;
  const run = demoRun(Number(id));
  return {
    title: run ? `Run #${id}: ${run.run.suite} (demo)` : "Demo run",
    description: run
      ? `${run.run.passed} of ${run.run.case_count} cases passed. Every input, output and grade from a recorded Diffscore run.`
      : undefined,
  };
}

export default async function DemoRunPage({ params }: Params) {
  const { id } = await params;
  const detail = demoRun(Number(id));
  if (!detail) notFound();
  return (
    <DemoRun
      detail={detail}
      diff={demoDiffForRun(detail.run.id)}
      suite={demoSuite(detail.run.suite_id)}
    />
  );
}
