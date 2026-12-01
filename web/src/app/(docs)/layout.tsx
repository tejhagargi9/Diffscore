import { DocsSidebar } from "@/components/docs/sidebar";
import { Shell } from "@/components/primitives";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

/** Developer docs: sidebar + article. Static and indexable. */
export default function DocsLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <SiteHeader variant="app" />
      <main id="main">
        <Shell className="py-10 sm:py-14">
          <div className="lg:flex lg:gap-12">
            <DocsSidebar />
            {children}
          </div>
        </Shell>
      </main>
      <SiteFooter variant="app" />
    </>
  );
}
