import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import { StructuredData } from "@/components/structured-data";
import { GraderLadder } from "@/components/sections/grader-ladder";
import { Hero } from "@/components/sections/hero";
import { HowItWorks } from "@/components/sections/how-it-works";
import { Install } from "@/components/sections/install";
import { JudgeTrust } from "@/components/sections/judge-trust";
import { NonGoals } from "@/components/sections/non-goals";
import { Significance } from "@/components/sections/significance";

export default function Home() {
  return (
    <>
      <StructuredData />
      <SiteHeader />
      <main id="main">
        <Hero />
        <HowItWorks />
        <Significance />
        <JudgeTrust />
        <GraderLadder />
        <Install />
        <NonGoals />
      </main>
      <SiteFooter />
    </>
  );
}
