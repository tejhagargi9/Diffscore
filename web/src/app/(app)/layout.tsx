import type { Metadata } from "next";
import { QueryProvider } from "@/components/query-provider";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

export const metadata: Metadata = {
  // The app screens show live data; keep them out of search results.
  robots: { index: false, follow: false },
};

/** Route group for the app screens: runs, a run, a diff. Shares chrome and the query cache. */
export default function AppLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <QueryProvider>
      <SiteHeader variant="app" />
      <main id="main">{children}</main>
      <SiteFooter variant="app" />
    </QueryProvider>
  );
}
