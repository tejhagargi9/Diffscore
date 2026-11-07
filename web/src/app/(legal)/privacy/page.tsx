import type { Metadata } from "next";
import Link from "next/link";
import { LegalList, LegalPage, LegalSection } from "@/components/legal";
import { SITE } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy",
  description:
    "Diffscore's website sets no cookies, runs no analytics and collects no personal data.",
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Privacy"
      updated="2026-11-07"
      lede="This site sets no cookies, runs no analytics and asks you for nothing. The rest of this page explains what that leaves."
    >
      <LegalSection heading="What this covers">
        <p>
          This policy covers {SITE.url.replace("https://", "")}, the marketing
          site you are reading now. Diffscore is pre-release software: there is
          no hosted product, no account to create and no customer data to hold.
          If that changes, this page changes with it.
        </p>
      </LegalSection>

      <LegalSection heading="What we collect">
        <p>
          Nothing. There is no sign-up, no contact form, no newsletter, no
          analytics script, no advertising network and no tracking pixel on this
          site. We do not build a profile of you, because we receive nothing to
          build one from.
        </p>
      </LegalSection>

      <LegalSection heading="What your browser stores">
        <p>
          One thing: your light or dark theme preference, kept in your browser&apos;s
          local storage so the site does not flash the wrong theme on your next
          visit. It never leaves your device and we never see it. Clearing your
          browser data removes it.
        </p>
        <p>This site sets no cookies.</p>
      </LegalSection>

      <LegalSection heading="What our host sees">
        <p>
          The site is served by Vercel. Like any web host, their servers
          necessarily process the information your browser sends in order to
          deliver the page and to protect the service from abuse — typically
          your IP address, user agent and the time of the request. That data is
          handled under Vercel&apos;s own privacy policy. We do not add our own
          logging on top of it, and we do not export, analyse or retain it.
        </p>
      </LegalSection>

      <LegalSection heading="Fonts and third-party requests">
        <p>
          The typefaces are downloaded at build time and served from this
          domain, so visiting the site makes no request to Google Fonts or any
          other third party. Loading a page here contacts our host and nobody
          else.
        </p>
      </LegalSection>

      <LegalSection heading="Links that leave the site">
        <p>
          Links to GitHub, PyPI and similar services take you to sites we do not
          operate. Once you follow one, that site&apos;s own privacy policy
          applies.
        </p>
      </LegalSection>

      <LegalSection heading="The tool itself">
        <p>
          Diffscore is designed to run on your own machine or in your own CI,
          with your own model-provider API keys. Keys and prompts stay in your
          environment and are sent only to the providers you configure. They are
          never transmitted to us, because there is no &ldquo;us&rdquo; to
          transmit them to — no server of ours sits in that path.
        </p>
      </LegalSection>

      <LegalSection heading="Your rights">
        <p>
          Data-protection law gives you rights over personal data an operator
          holds about you — access, correction, erasure and so on. We hold none,
          so there is nothing for us to return or delete. For the request logs
          described above, those rights are exercised against our host.
        </p>
      </LegalSection>

      <LegalSection heading="Changes">
        <p>
          If Diffscore gains accounts, a hosted runner or anything else that
          processes your data, this page will be updated before that ships, and
          the date at the top will change.
        </p>
      </LegalSection>

      <LegalSection heading="Contact">
        <LegalList
          items={[
            <>
              Open an issue at{" "}
              <Link
                href={`${SITE.repo}/issues`}
                className="text-foreground underline underline-offset-4"
                target="_blank"
                rel="noreferrer noopener"
              >
                github.com/tejhagargi9/Diffscore
              </Link>
            </>,
            <>Diffscore is maintained by {SITE.author}.</>,
          ]}
        />
      </LegalSection>
    </LegalPage>
  );
}
