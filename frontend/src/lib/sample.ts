import type { Finding, LawId, NotAssessedCheck, PassedCheck } from "./types";

/* A fictional shop on a reserved domain, used for the demo report. */
export const SAMPLE_URL = "https://haathi-crafts.example";

export const SAMPLE_PAGES = [
  "/",
  "/privacy-policy",
  "/terms",
  "/contact",
  "/shop/brass-diya-set",
  "/cart",
  "/checkout",
  "/refunds",
];

export const SAMPLE_FINDINGS: Finding[] = [
  {
    id: "f-withdraw",
    area: "privacy",
    severity: "high",
    title: "The privacy notice gives no way to withdraw consent",
    explanation:
      "Visitors agree to data collection just by using the site, and the notice never says how they can take that agreement back. The law expects withdrawing to be as easy as agreeing.",
    evidence: [
      {
        kind: "text",
        url: "/privacy-policy",
        excerpt:
          "By using our website you agree to the collection and use of your information as described here. We may update this policy at any time without notice.",
        marks: ["By using our website you agree", "without notice"],
      },
    ],
    clauseIds: ["dpdp-6-4", "dpdpr-3", "gdpr-7-3"],
    fix: "Add a section titled “Withdrawing your consent” with a one-click link or a named email address, and replace “by using our website you agree” with an explicit opt-in.",
    method: "llm",
  },
  {
    id: "f-trackers",
    area: "cookies",
    severity: "high",
    title: "Three trackers load before the visitor makes a choice",
    explanation:
      "Analytics and advertising scripts set cookies on the first page load, before the cookie banner is answered. Only strictly necessary storage may happen without consent.",
    evidence: [
      {
        kind: "request",
        url: "/",
        requests: [
          { host: "connect.facebook.net", firedBeforeConsent: true, purpose: "Advertising pixel" },
          { host: "www.googletagmanager.com", firedBeforeConsent: true, purpose: "Analytics" },
          { host: "static.hotjar.com", firedBeforeConsent: true, purpose: "Session recording" },
          { host: "checkout.razorpay.com", firedBeforeConsent: false, purpose: "Payments (on checkout only)" },
        ],
      },
    ],
    clauseIds: ["eprivacy-5-3", "dpdp-6-1"],
    fix: "Load analytics, advertising and session-recording tags only after the visitor accepts them. Most tag managers support a consent trigger for this.",
    method: "rule",
  },
  {
    id: "f-banner",
    area: "cookies",
    severity: "medium",
    title: "The cookie banner offers “Accept” but no way to refuse",
    explanation:
      "A banner with a single button makes agreeing the only option, so the consent is not freely given. Refusing should take no more effort than accepting.",
    evidence: [
      {
        kind: "element",
        url: "/",
        selector: "#cookie-bar",
        snippet: '<div id="cookie-bar">We use cookies to improve your experience. <button>Accept</button></div>',
        count: 1,
      },
    ],
    clauseIds: ["dpdp-6-1", "eprivacy-5-3"],
    fix: "Add a “Reject non-essential” button with the same size and prominence as “Accept”, and a link to choose by category.",
    method: "rule",
  },
  {
    id: "f-contact",
    area: "privacy",
    severity: "medium",
    title: "No contact person for questions about personal data",
    explanation:
      "The notice and contact page do not name anyone who answers data questions or handles complaints. The general support inbox is listed only for orders.",
    evidence: [
      {
        kind: "absence",
        url: "/privacy-policy, /contact",
        searched: "data protection officer, grievance officer, privacy contact, email in privacy section",
      },
    ],
    clauseIds: ["dpdp-8-9", "dpdp-8-10"],
    fix: "Publish the name or role, email address and response time of the person who handles privacy questions and complaints, in the privacy notice itself.",
    method: "llm",
  },
  {
    id: "f-purpose",
    area: "privacy",
    severity: "medium",
    title: "Purposes for using data are stated too vaguely",
    explanation:
      "The notice lists what is collected but ties it to open-ended purposes. Each type of data should be matched to a specific purpose a visitor can understand.",
    evidence: [
      {
        kind: "text",
        url: "/privacy-policy",
        excerpt:
          "We collect your name, phone number, address and browsing activity to improve our services and for other business purposes.",
        marks: ["and for other business purposes"],
      },
    ],
    clauseIds: ["dpdp-5-1", "dpdpr-3", "gdpr-13-1-c"],
    fix: "List each type of data with its purpose, for example “Phone number: to send delivery updates”. Remove catch-all phrases.",
    method: "llm",
  },
  {
    id: "f-retention",
    area: "privacy",
    severity: "low",
    title: "The notice does not say how long data is kept",
    explanation:
      "There is no retention period or rule for deleting data once an order is complete or an account is closed.",
    evidence: [
      {
        kind: "absence",
        url: "/privacy-policy",
        searched: "retention, retain, delete, erase, storage period",
      },
    ],
    clauseIds: ["dpdp-8-7", "gdpr-13-2-a"],
    fix: "State how long each kind of data is kept, for example “Order records: 8 years for tax purposes; marketing contacts: until you unsubscribe”.",
    method: "llm",
  },
  {
    id: "f-grievance",
    area: "ecommerce",
    severity: "medium",
    title: "No grievance officer is listed for shoppers",
    explanation:
      "Online sellers must display a grievance officer's name, designation and contact details. The site lists only a customer care number.",
    evidence: [
      {
        kind: "absence",
        url: "/contact, footer on all pages",
        searched: "grievance officer, nodal officer, designation with email",
      },
    ],
    clauseIds: ["ecom-4-4", "ecom-4-1"],
    fix: "Add a grievance officer section to the contact page and footer with name, designation, email and phone number.",
    method: "rule",
  },
  {
    id: "f-contrast",
    area: "accessibility",
    severity: "medium",
    title: "Button text is hard to read against its background",
    explanation:
      "The “Add to cart” buttons use light grey text on saffron, at a contrast ratio of 2.9:1. Normal-size text needs at least 4.5:1.",
    evidence: [
      {
        kind: "element",
        url: "/shop/brass-diya-set",
        selector: "button.add-to-cart",
        snippet: '<button class="add-to-cart" style="color:#f1f1f1;background:#f4a340">Add to cart</button>',
        count: 24,
      },
    ],
    clauseIds: ["wcag-1-4-3"],
    fix: "Use dark text (for example #1f1f1f) on the saffron buttons, or darken the background until the ratio reaches 4.5:1.",
    method: "rule",
  },
  {
    id: "f-alt",
    area: "accessibility",
    severity: "low",
    title: "Product images have no text alternative",
    explanation: "Screen reader users hear only a file name for most product photos.",
    evidence: [
      {
        kind: "element",
        url: "/shop/brass-diya-set",
        selector: "img:not([alt])",
        snippet: '<img src="/media/IMG_4471.jpg">',
        count: 14,
      },
    ],
    clauseIds: ["wcag-1-1-1"],
    fix: "Describe each product photo in its alt attribute, for example alt=\"Set of five brass diyas on a wooden tray\".",
    method: "rule",
  },
  {
    id: "f-label",
    area: "accessibility",
    severity: "low",
    title: "The newsletter email field has no label",
    explanation: "The field relies on placeholder text, which disappears while typing and is not read by all screen readers.",
    evidence: [
      {
        kind: "element",
        url: "/",
        selector: "footer input[type=email]",
        snippet: '<input type="email" placeholder="Your email">',
        count: 1,
      },
    ],
    clauseIds: ["wcag-3-3-2"],
    fix: "Add a visible <label> such as “Email for newsletter” linked to the field with a for attribute.",
    method: "rule",
  },
];

export const SAMPLE_PASSED: PassedCheck[] = [
  { id: "p-notice", area: "privacy", title: "A privacy notice is linked from every page", clauseIds: ["dpdp-5-1"] },
  { id: "p-legal", area: "ecommerce", title: "Legal name and registered address are shown", clauseIds: ["ecom-4-1"] },
  { id: "p-refund", area: "ecommerce", title: "Return and refund policy is published", clauseIds: ["ecom-refund"] },
  { id: "p-lang", area: "accessibility", title: "Every page declares its language", clauseIds: [] },
];

export const SAMPLE_NOT_ASSESSED: NotAssessedCheck[] = [
  {
    id: "n-board",
    area: "privacy",
    title: "The notice explains how to complain to the Data Protection Board",
    clauseIds: ["dpdp-5-1"],
    reason: "unclear",
  },
];

export const DEFAULT_LAWS: LawId[] = ["dpdp-act-2023", "dpdp-rules-2025", "eprivacy", "wcag-22", "ecom-rules-2020"];
