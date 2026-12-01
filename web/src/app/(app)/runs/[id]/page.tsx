import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { RunView } from "@/components/app/run-view";

type Params = { params: Promise<{ id: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { id } = await params;
  return { title: `Run #${id}` };
}

export default async function RunPage({ params }: Params) {
  const { id } = await params;
  const runId = Number(id);
  if (!Number.isInteger(runId) || runId < 1) notFound();
  return <RunView id={runId} />;
}
