import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

/** The recorded demo: static pages, no API needed, and indexable (unlike the live app). */
export default function DemoLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <SiteHeader variant="app" />
      <main id="main">{children}</main>
      <SiteFooter variant="app" />
    </>
  );
}
