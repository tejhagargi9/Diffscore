/** The developer docs, in reading order. Drives the sidebar, prev/next links and the sitemap. */

export type DocPage = { slug: string; title: string; description: string };
export type DocSection = { title: string; pages: DocPage[] };

export const DOCS: DocSection[] = [
  {
    title: "Get started",
    pages: [
      {
        slug: "",
        title: "Introduction",
        description: "What Diffscore is, the problem it solves, and how it works in one minute.",
      },
      {
        slug: "installation",
        title: "Installation",
        description: "Install from PyPI, the optional extras, and upgrading.",
      },
      {
        slug: "quickstart",
        title: "Quick start",
        description: "From pip install to your first verdict in five minutes.",
      },
      {
        slug: "providers",
        title: "Providers & API keys",
        description: "Which models work, how to give Diffscore a key, rate limits and costs.",
      },
    ],
  },
  {
    title: "Core concepts",
    pages: [
      {
        slug: "suites",
        title: "Writing suites",
        description: "The suite file: prompt, model, cases, template variables, RAG inputs.",
      },
      {
        slug: "graders",
        title: "Graders",
        description: "Every check a case can run, with options and examples.",
      },
      {
        slug: "verdict",
        title: "The verdict",
        description: "Baselines, the p-value, how many cases you need, and exit codes.",
      },
      {
        slug: "judge",
        title: "LLM judge & calibration",
        description: "Rubrics, blinding, evidence, labelling, Cohen's kappa and bias checks.",
      },
    ],
  },
  {
    title: "Reference",
    pages: [
      {
        slug: "cli",
        title: "CLI reference",
        description: "Every diffscore command and option.",
      },
      {
        slug: "configuration",
        title: "Configuration",
        description: "Every setting, its default, and where to put it.",
      },
      {
        slug: "http-api",
        title: "Self-hosting & HTTP API",
        description: "Run the API and worker, and the endpoints they serve.",
      },
    ],
  },
  {
    title: "Guides",
    pages: [
      {
        slug: "ci",
        title: "Running in CI",
        description: "Fail a pull request only on a real regression.",
      },
      {
        slug: "shipping",
        title: "Shipping better LLM features",
        description: "A practical playbook for prompts, RAG, model upgrades and teams.",
      },
      {
        slug: "troubleshooting",
        title: "Troubleshooting",
        description: "Real errors and what to do about them.",
      },
    ],
  },
];

export const ALL_DOCS: DocPage[] = DOCS.flatMap((s) => s.pages);

export const docHref = (slug: string) => (slug ? `/docs/${slug}` : "/docs");

export function docBySlug(slug: string): DocPage {
  const page = ALL_DOCS.find((p) => p.slug === slug);
  if (!page) throw new Error(`unknown doc page: ${slug}`);
  return page;
}

export function neighbours(slug: string): { prev?: DocPage; next?: DocPage } {
  const i = ALL_DOCS.findIndex((p) => p.slug === slug);
  return { prev: ALL_DOCS[i - 1], next: ALL_DOCS[i + 1] };
}

/** Page metadata from the nav, so titles never drift from the sidebar. */
export function docMeta(slug: string) {
  const page = docBySlug(slug);
  return {
    title: `${page.title} · Docs`,
    description: page.description,
    alternates: { canonical: docHref(slug) },
  };
}
