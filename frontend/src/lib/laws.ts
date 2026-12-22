import type { Area, LawId } from "./types";

/** Names of the laws in the product. Their texts come from the backend, through `useLaws`. */
export const LAW_NAME: Record<LawId, string> = {
  "dpdp-act-2023": "DPDP Act 2023",
  "dpdp-rules-2025": "DPDP Rules 2025",
  gdpr: "GDPR",
  eprivacy: "ePrivacy Directive",
  "wcag-22": "WCAG 2.2",
  "ecom-rules-2020": "E-Commerce Rules 2020",
};

/** The Act and its Rules are checked together. */
export const CHECKED_LAWS: LawId[] = ["dpdp-act-2023", "dpdp-rules-2025"];
export const COMING_SOON: LawId[] = ["gdpr", "eprivacy", "wcag-22", "ecom-rules-2020"];

/** When every duty the checks look at comes into force. See "Commencement" in docs/decisions.md. */
export const DUTIES_START = "2027-05-13";

export const AREA_LABEL: Record<Area, string> = {
  privacy: "Data protection",
  cookies: "Cookies and tracking",
  accessibility: "Accessibility",
  ecommerce: "E-commerce",
};

export const AREA_ORDER: Area[] = ["privacy", "cookies", "accessibility", "ecommerce"];

export function formatDate(iso: string | number): string {
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
}
