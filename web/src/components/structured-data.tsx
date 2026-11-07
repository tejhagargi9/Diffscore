import { SITE } from "@/lib/site";

/**
 * JSON-LD for the landing page.
 *
 * Deliberately conservative: no aggregateRating, no review count, no
 * softwareVersion. Those are the fields Google penalises when they can't be
 * corroborated on the page, and inventing them for a pre-release project is
 * exactly the sort of thing that earns a structured-data manual action.
 * Everything below is stated somewhere in the visible copy.
 */
export function StructuredData() {
  const graph = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "WebSite",
        "@id": `${SITE.url}/#website`,
        url: SITE.url,
        name: SITE.name,
        description: SITE.description,
        inLanguage: "en",
        publisher: { "@id": `${SITE.url}/#author` },
      },
      {
        "@type": "Person",
        "@id": `${SITE.url}/#author`,
        name: SITE.author,
      },
      {
        "@type": "SoftwareApplication",
        "@id": `${SITE.url}/#software`,
        name: SITE.name,
        description: SITE.description,
        url: SITE.url,
        applicationCategory: "DeveloperApplication",
        applicationSubCategory: "Testing and evaluation",
        operatingSystem: "Linux, macOS, Windows",
        isAccessibleForFree: true,
        offers: {
          "@type": "Offer",
          price: "0",
          priceCurrency: "USD",
        },
        author: { "@id": `${SITE.url}/#author` },
        codeRepository: SITE.repo,
        programmingLanguage: "Python",
      },
    ],
  };

  return (
    <script
      type="application/ld+json"
      // The payload is built from our own constants, never user input.
      dangerouslySetInnerHTML={{ __html: JSON.stringify(graph) }}
    />
  );
}
