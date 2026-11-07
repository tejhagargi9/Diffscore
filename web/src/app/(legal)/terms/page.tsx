import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage, LegalSection } from "@/components/legal";
import { SITE } from "@/lib/site";

export const metadata: Metadata = {
  title: "Terms",
  description:
    "The terms covering use of the Diffscore website and the pre-release Diffscore software.",
  alternates: { canonical: "/terms" },
};

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms"
      updated="2026-11-07"
      lede="Diffscore is free, open-source, pre-release software. It comes with no warranty, and you are responsible for what you run with it."
    >
      <LegalSection heading="Who you are agreeing with">
        <p>
          Diffscore is an independent open-source project maintained by{" "}
          {SITE.author}. It is not a company, and nothing here creates an
          employment, partnership or agency relationship. By using this site or
          the software, you accept these terms.
        </p>
      </LegalSection>

      <LegalSection heading="The website">
        <p>
          This site is informational. It describes software that is still being
          built, so the features, timelines and examples shown here may change
          or disappear. Nothing on it is a promise that a given capability will
          ship, and nothing on it is professional advice.
        </p>
      </LegalSection>

      <LegalSection heading="The software">
        <p>
          Diffscore is published as source on{" "}
          <Link
            href={SITE.repo}
            className="text-foreground underline underline-offset-4"
            target="_blank"
            rel="noreferrer noopener"
          >
            GitHub
          </Link>
          . Your use of the code is governed by the licence file published in
          that repository, which takes precedence over this page for anything to
          do with copying, modifying or redistributing it.
        </p>
        <p>
          The software is pre-release. Interfaces, scoring behaviour and stored
          data formats can change between versions without notice.
        </p>
      </LegalSection>

      <LegalSection heading="Your providers, your bill">
        <p>
          Diffscore runs against model providers using API keys you supply.
          Every call it makes on your behalf is billed to your account by that
          provider, under their terms. You are responsible for the cost of those
          calls, for keeping your keys secure, and for complying with the terms
          of each provider you point it at.
        </p>
      </LegalSection>

      <LegalSection heading="Acceptable use">
        <p>
          Do not use this site or the software to break the law, to infringe
          someone else&apos;s rights, or to attack, overload or probe
          infrastructure you do not own. Do not misrepresent the project&apos;s
          output as an independent audit or certification of a model&apos;s
          safety or fitness.
        </p>
      </LegalSection>

      <LegalSection heading="Scores are evidence, not proof">
        <p>
          Diffscore reports statistical comparisons between runs. Those results
          depend on the suite you wrote, the labels you gave it and the judge
          you configured, and they can be wrong. Treat them as one input to your
          decision to ship, not as a guarantee that a change is safe. You remain
          responsible for what you deploy.
        </p>
      </LegalSection>

      <LegalSection heading="No warranty">
        <p>
          The site and the software are provided &ldquo;as is&rdquo; and
          &ldquo;as available&rdquo;, without warranty of any kind, express or
          implied, including fitness for a particular purpose, merchantability
          and non-infringement. We do not warrant that they will be
          uninterrupted, error-free or accurate.
        </p>
      </LegalSection>

      <LegalSection heading="Limitation of liability">
        <p>
          To the fullest extent the law allows, the maintainer is not liable for
          any indirect, incidental, special or consequential damages, nor for
          lost profits, lost data or model-provider costs, arising from your use
          of the site or the software. Some jurisdictions do not allow these
          exclusions, in which case they apply only as far as permitted.
        </p>
      </LegalSection>

      <LegalSection heading="Changes">
        <p>
          These terms may change as the project does. Material changes will be
          reflected in the date at the top of this page. Continuing to use the
          site after a change means you accept the revised terms.
        </p>
      </LegalSection>

      <LegalSection heading="Governing law">
        <p>
          These terms are governed by the laws of India, and the courts of
          Bengaluru, Karnataka have exclusive jurisdiction over any dispute
          arising from them.
        </p>
      </LegalSection>

      <LegalSection heading="Contact">
        <p>
          Questions about these terms belong in an issue at{" "}
          <Link
            href={`${SITE.repo}/issues`}
            className="text-foreground underline underline-offset-4"
            target="_blank"
            rel="noreferrer noopener"
          >
            github.com/tejhagargi9/Diffscore
          </Link>
          .
        </p>
      </LegalSection>
    </LegalPage>
  );
}
