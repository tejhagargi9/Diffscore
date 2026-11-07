import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono, Space_Grotesk } from "next/font/google";
import { ThemeProvider } from "@/components/theme-provider";
import "./globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
  display: "swap",
});

/** The brand's wordmark face. Carries the display sizes too. */
const spaceGrotesk = Space_Grotesk({
  variable: "--font-space-grotesk",
  subsets: ["latin"],
  display: "swap",
});

const title = "Diffscore";
const description =
  "Pre-deploy regression tests for LLM prompts, with scoring you can verify.";

export const metadata: Metadata = {
  metadataBase: new URL("https://diffscore.space"),
  title: {
    default: `${title} — ${description}`,
    template: `%s · ${title}`,
  },
  description,
  applicationName: title,
  keywords: [
    "LLM evaluation",
    "prompt regression testing",
    "LLM-as-judge",
    "Cohen's kappa",
    "McNemar test",
    "prompt engineering",
    "CI for prompts",
  ],
  authors: [{ name: "Tej Hagargi" }],
  openGraph: {
    type: "website",
    url: "https://diffscore.space",
    siteName: title,
    title,
    description,
    images: [
      {
        url: "/social/og-image.png",
        width: 1200,
        height: 630,
        alt: `${title} — ${description}`,
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title,
    description,
    images: ["/social/twitter-card.png"],
  },
  // Paths and filenames come from diffscore-brand/head-snippet.html.
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/svg/favicon.svg", type: "image/svg+xml" },
      { url: "/icons/favicon-32x32.png", sizes: "32x32", type: "image/png" },
      { url: "/icons/favicon-16x16.png", sizes: "16x16", type: "image/png" },
    ],
    apple: [{ url: "/icons/apple-touch-icon.png" }],
  },
  manifest: "/site.webmanifest",
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#0E7C66" },
    { media: "(prefers-color-scheme: dark)", color: "#121417" },
  ],
  colorScheme: "light dark",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body
        className={`${inter.variable} ${jetbrainsMono.variable} ${spaceGrotesk.variable}`}
      >
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          enableSystem
          disableTransitionOnChange
        >
          <a
            href="#main"
            className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
          >
            Skip to content
          </a>
          {children}
        </ThemeProvider>
      </body>
    </html>
  );
}
