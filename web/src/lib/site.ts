/**
 * One source of truth for everything the metadata, sitemap, robots file and
 * JSON-LD need. These used to be duplicated string literals in layout.tsx;
 * keeping them here is what stops the canonical URL and the sitemap drifting
 * apart when the domain changes.
 */
export const SITE = {
  url: "https://diffscore.space",
  name: "Diffscore",

  /**
   * The <title> and the search-result headline. Google truncates around 60
   * characters, so this stays short and front-loads the two phrases people
   * actually search for: prompt regression testing, LLM.
   */
  title: "Diffscore — Prompt regression testing for LLMs",

  /**
   * Social cards have far more room than a SERP, so they get the full
   * positioning line instead of the truncated one.
   */
  socialTitle:
    "Diffscore — Pre-deploy regression tests for LLM prompts, with scoring you can verify.",

  /** ~85 chars: under the ~155 Google renders, and it reads as a sentence. */
  description:
    "Pre-deploy regression tests for LLM prompts, with scoring you can verify.",

  author: "Tej Hagargi",
  repo: "https://github.com/tejhagargi9/Diffscore",

  keywords: [
    "LLM evaluation",
    "prompt regression testing",
    "LLM-as-judge",
    "Cohen's kappa",
    "McNemar test",
    "prompt engineering",
    "CI for prompts",
    "prompt testing",
    "eval harness",
  ],
} as const;

/** Repo URL. Lives here (not in a "use client" file) so server components can import it. */
export const GITHUB_URL = SITE.repo;
