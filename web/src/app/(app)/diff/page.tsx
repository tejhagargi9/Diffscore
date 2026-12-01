import type { Metadata } from "next";
import { Suspense } from "react";
import { DiffView } from "@/components/app/diff-view";

export const metadata: Metadata = { title: "Diff" };

export default function DiffPage() {
  // useSearchParams needs a Suspense boundary to prerender.
  return (
    <Suspense>
      <DiffView />
    </Suspense>
  );
}
