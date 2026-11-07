import { Section, SectionHeading, Shell } from "@/components/primitives";
import { NON_GOALS } from "@/lib/sample-data";

export function NonGoals() {
  return (
    <Section id="scope">
      <Shell>
        <SectionHeading
          eyebrow="Scope"
          title="What it deliberately isn't."
          lede="Langfuse, Braintrust and Promptfoo all exist and all do more. Diffscore does one thing — pre-deploy regression tests with scoring you can verify — and everything below is a thing it will not grow into."
        />

        <div className="hairline-grid mt-12 grid overflow-hidden rounded-xl sm:grid-cols-2">
          {NON_GOALS.map((item) => (
            <div key={item.title} className="flex min-w-0 flex-col gap-2 bg-card p-5">
              <h3 className="text-[0.9375rem] font-semibold tracking-tight">
                {item.title}
              </h3>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {item.body}
              </p>
            </div>
          ))}
        </div>
      </Shell>
    </Section>
  );
}
