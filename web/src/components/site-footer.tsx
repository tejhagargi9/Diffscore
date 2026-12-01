import { Logo, Wordmark } from "@/components/logo";
import { Eyebrow, Shell } from "@/components/primitives";
import { GITHUB_URL } from "@/components/site-header";

const COLUMNS = [
  {
    heading: "Product",
    links: [
      { label: "How it works", href: "#how" },
      { label: "The verdict", href: "#verdict" },
      { label: "The judge", href: "#judge" },
      { label: "Graders", href: "#graders" },
      { label: "Install", href: "#install" },
    ],
  },
  {
    heading: "Source",
    links: [
      { label: "GitHub", href: GITHUB_URL, external: true },
      { label: "PyPI", href: "https://pypi.org/project/diffscore/", external: true },
      { label: "MIT licence", href: `${GITHUB_URL}/blob/main/LICENSE`, external: true },
      { label: "Issues", href: `${GITHUB_URL}/issues`, external: true },
    ],
  },
  {
    heading: "Legal",
    links: [
      { label: "Privacy", href: "/privacy" },
      { label: "Terms", href: "/terms" },
    ],
  },
];

export function SiteFooter({ variant = "site" }: { variant?: "site" | "app" }) {
  return (
    <footer className="border-t border-border bg-canvas py-14">
      <Shell>
        <div className="grid gap-10 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
          <div className="flex flex-col gap-4">
            <div className="flex items-center gap-2.5">
              <Logo className="size-7" dashed={false} />
              <Wordmark />
            </div>
            <p className="max-w-[30ch] text-sm leading-relaxed text-muted-foreground">
              Pre-deploy regression tests for LLM prompts, with scoring you can
              verify.
            </p>
            <p className="text-xs text-subtle-foreground">
              Your provider keys are encrypted at rest and never logged. Prompt
              content is not stored for analytics.
            </p>
          </div>

          <div className="grid gap-8 sm:grid-cols-3">
            {COLUMNS.map((col) => (
              <div key={col.heading} className="flex flex-col gap-3">
                <Eyebrow>{col.heading}</Eyebrow>
                <ul className="flex flex-col gap-2">
                  {col.links.map((link) => (
                    <li key={link.label}>
                      <a
                        href={link.href}
                        {...("external" in link && link.external
                          ? { target: "_blank", rel: "noreferrer noopener" }
                          : {})}
                        className="rounded text-sm text-muted-foreground transition-colors duration-150 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                      >
                        {link.label}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-12 flex flex-col gap-3 border-t border-border pt-6 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-subtle-foreground">
            © {new Date().getFullYear()} Tej Hagargi. MIT licensed.
          </p>
          {variant === "site" ? (
            <p className="text-xs text-subtle-foreground">
              Figures on this page are sample data until the judge is calibrated.
            </p>
          ) : null}
        </div>
      </Shell>
    </footer>
  );
}
