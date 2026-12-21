import type { Area, Clause, Law, LawId } from "./types";

/*
 * Sample knowledge base. Clause texts are short excerpts for the demo UI.
 * The real system will serve versioned, chunked texts from the RAG store.
 */
export const LAWS: Law[] = [
  {
    id: "dpdp-act-2023",
    shortName: "DPDP Act 2023",
    title: "Digital Personal Data Protection Act, 2023",
    jurisdiction: "India",
    versionDate: "2023-08-11",
    versionNote: "As published in the Gazette of India",
    areas: ["privacy", "cookies"],
    sourceUrl: "https://www.meity.gov.in/",
    clauses: [
      {
        id: "dpdp-5-1",
        lawId: "dpdp-act-2023",
        ref: "s. 5(1)",
        heading: "Notice",
        text: "Every request made to a Data Principal under section 6 for consent shall be accompanied or preceded by a notice given by the Data Fiduciary to the Data Principal, informing her of the personal data and the purpose for which the same is proposed to be processed, the manner in which she may exercise her rights, and the manner in which she may make a complaint to the Board.",
      },
      {
        id: "dpdp-6-1",
        lawId: "dpdp-act-2023",
        ref: "s. 6(1)",
        heading: "Consent",
        text: "The consent given by the Data Principal shall be free, specific, informed, unconditional and unambiguous with a clear affirmative action, and shall signify an agreement to the processing of her personal data for the specified purpose.",
      },
      {
        id: "dpdp-6-4",
        lawId: "dpdp-act-2023",
        ref: "s. 6(4)",
        heading: "Withdrawal of consent",
        text: "Where consent given by the Data Principal is the basis of processing of personal data, such Data Principal shall have the right to withdraw her consent at any time, with the ease of doing so being comparable to the ease with which such consent was given.",
      },
      {
        id: "dpdp-8-7",
        lawId: "dpdp-act-2023",
        ref: "s. 8(7)",
        heading: "Erasure when purpose is served",
        text: "A Data Fiduciary shall erase personal data upon the Data Principal withdrawing her consent or as soon as it is reasonable to assume that the specified purpose is no longer being served, whichever is earlier.",
      },
      {
        id: "dpdp-8-9",
        lawId: "dpdp-act-2023",
        ref: "s. 8(9)",
        heading: "Published contact for questions",
        text: "A Data Fiduciary shall publish the business contact information of a Data Protection Officer, if applicable, or a person who is able to answer on behalf of the Data Fiduciary the questions raised by the Data Principal about the processing of her personal data.",
      },
      {
        id: "dpdp-8-10",
        lawId: "dpdp-act-2023",
        ref: "s. 8(10)",
        heading: "Grievance redressal",
        text: "A Data Fiduciary shall establish an effective mechanism to redress the grievances of Data Principals.",
      },
    ],
  },
  {
    id: "dpdp-rules-2025",
    shortName: "DPDP Rules 2025",
    title: "Digital Personal Data Protection Rules, 2025",
    jurisdiction: "India",
    versionDate: "2025-11-13",
    versionNote: "As notified",
    areas: ["privacy"],
    sourceUrl: "https://www.meity.gov.in/",
    clauses: [
      {
        id: "dpdpr-3",
        lawId: "dpdp-rules-2025",
        ref: "r. 3",
        heading: "Notice given by Data Fiduciary",
        text: "The notice shall be understandable independently of any other information, and shall give, in clear and plain language, an itemised description of the personal data and the specified purpose, along with a communication link through which the Data Principal may withdraw consent, exercise her rights and make a complaint to the Board.",
      },
    ],
  },
  {
    id: "gdpr",
    shortName: "GDPR",
    title: "General Data Protection Regulation (EU) 2016/679",
    jurisdiction: "European Union",
    versionDate: "2016-05-04",
    versionNote: "Official Journal text, with corrigenda",
    areas: ["privacy", "cookies"],
    sourceUrl: "https://eur-lex.europa.eu/eli/reg/2016/679/oj",
    clauses: [
      {
        id: "gdpr-7-3",
        lawId: "gdpr",
        ref: "Art. 7(3)",
        heading: "Withdrawing consent",
        text: "The data subject shall have the right to withdraw his or her consent at any time. It shall be as easy to withdraw as to give consent.",
      },
      {
        id: "gdpr-13-1-c",
        lawId: "gdpr",
        ref: "Art. 13(1)(c)",
        heading: "Purposes and legal basis",
        text: "The controller shall provide the purposes of the processing for which the personal data are intended as well as the legal basis for the processing.",
      },
      {
        id: "gdpr-13-2-a",
        lawId: "gdpr",
        ref: "Art. 13(2)(a)",
        heading: "Storage period",
        text: "The controller shall provide the period for which the personal data will be stored, or if that is not possible, the criteria used to determine that period.",
      },
    ],
  },
  {
    id: "eprivacy",
    shortName: "ePrivacy Directive",
    title: "Directive 2002/58/EC on privacy and electronic communications",
    jurisdiction: "European Union",
    versionDate: "2009-11-25",
    versionNote: "As amended by Directive 2009/136/EC",
    areas: ["cookies"],
    sourceUrl: "https://eur-lex.europa.eu/eli/dir/2002/58/oj",
    clauses: [
      {
        id: "eprivacy-5-3",
        lawId: "eprivacy",
        ref: "Art. 5(3)",
        heading: "Storing information on a user's device",
        text: "The storing of information, or the gaining of access to information already stored, in the terminal equipment of a subscriber or user is only allowed on condition that the subscriber or user concerned has given his or her consent, having been provided with clear and comprehensive information. This does not prevent storage or access that is strictly necessary to provide a service explicitly requested.",
      },
    ],
  },
  {
    id: "wcag-22",
    shortName: "WCAG 2.2",
    title: "Web Content Accessibility Guidelines 2.2",
    jurisdiction: "International (W3C)",
    versionDate: "2024-12-12",
    versionNote: "W3C Recommendation",
    areas: ["accessibility"],
    sourceUrl: "https://www.w3.org/TR/WCAG22/",
    clauses: [
      {
        id: "wcag-1-1-1",
        lawId: "wcag-22",
        ref: "SC 1.1.1",
        heading: "Non-text content (Level A)",
        text: "All non-text content that is presented to the user has a text alternative that serves the equivalent purpose.",
      },
      {
        id: "wcag-1-4-3",
        lawId: "wcag-22",
        ref: "SC 1.4.3",
        heading: "Contrast, minimum (Level AA)",
        text: "The visual presentation of text and images of text has a contrast ratio of at least 4.5:1, except for large text, which needs at least 3:1.",
      },
      {
        id: "wcag-3-3-2",
        lawId: "wcag-22",
        ref: "SC 3.3.2",
        heading: "Labels or instructions (Level A)",
        text: "Labels or instructions are provided when content requires user input.",
      },
    ],
  },
  {
    id: "ecom-rules-2020",
    shortName: "E-Commerce Rules 2020",
    title: "Consumer Protection (E-Commerce) Rules, 2020",
    jurisdiction: "India",
    versionDate: "2020-07-23",
    versionNote: "As notified",
    areas: ["ecommerce"],
    sourceUrl: "https://consumeraffairs.nic.in/",
    clauses: [
      {
        id: "ecom-4-1",
        lawId: "ecom-rules-2020",
        ref: "r. 4(1)",
        heading: "Information to display",
        text: "Every e-commerce entity shall provide, in a clear and accessible manner on its platform, its legal name, the principal geographic address of its headquarters and branches, the name and details of its website, and contact details of customer care as well as of the grievance officer.",
      },
      {
        id: "ecom-4-4",
        lawId: "ecom-rules-2020",
        ref: "r. 4(4)",
        heading: "Grievance officer",
        text: "Every e-commerce entity shall establish an adequate grievance redressal mechanism and shall appoint a grievance officer for consumer grievance redressal, and shall display the name, contact details and designation of such officer on its platform.",
      },
      {
        id: "ecom-refund",
        lawId: "ecom-rules-2020",
        ref: "r. 5(3)(b)",
        heading: "Return and refund information",
        text: "Information relating to return, refund, exchange, warranty and guarantee, delivery and shipment, modes of payment, and grievance redressal mechanism shall be provided.",
      },
    ],
  },
];

const lawById = new Map(LAWS.map((l) => [l.id, l]));
const clauseById = new Map(LAWS.flatMap((l) => l.clauses).map((c) => [c.id, c]));

export function getLaw(id: LawId): Law {
  const law = lawById.get(id);
  if (!law) throw new Error(`Unknown law: ${id}`);
  return law;
}

export function getClause(id: string): Clause | undefined {
  return clauseById.get(id);
}

export const AREA_LABEL: Record<Area, string> = {
  privacy: "Data protection",
  cookies: "Cookies and tracking",
  accessibility: "Accessibility",
  ecommerce: "E-commerce",
};

export const AREA_ORDER: Area[] = ["privacy", "cookies", "accessibility", "ecommerce"];

export function formatDate(iso: string | number): string {
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}
