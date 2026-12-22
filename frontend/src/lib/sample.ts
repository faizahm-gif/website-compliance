import { CHECKED_LAWS } from "./laws";
import type { Scan } from "./types";

const started = Date.parse("2026-12-18T10:42:00+05:30");

/** A made-up report for a fictional shop on a reserved domain. It has one result for each of the six checks. */
export const SAMPLE_SCAN: Scan = {
  id: "sample",
  isSample: true,
  url: "https://haathi-crafts.example",
  lawIds: CHECKED_LAWS,
  startedAt: started,
  finishedAt: started + 94_000,
  status: "complete",
  agents: [
    { agent: "crawler", status: "done" },
    { agent: "privacy", status: "done" },
    { agent: "cookies", status: "skipped" },
    { agent: "accessibility", status: "skipped" },
    { agent: "ecommerce", status: "skipped" },
    { agent: "report", status: "done" },
  ],
  log: [],
  pagesVisited: ["/", "/privacy-policy", "/terms", "/contact", "/checkout", "/refunds"],
  findings: [
    {
      id: "c3",
      area: "privacy",
      severity: "high",
      title: "The privacy notice gives no way to withdraw consent",
      explanation:
        "Visitors agree to data collection just by using the site, and the notice never says how they can take that agreement back or use their other rights. The law expects withdrawing to be as easy as agreeing.",
      evidence: [
        {
          kind: "text",
          url: "/privacy-policy",
          excerpt:
            "By using our website you agree to the collection and use of your information as described here. We may update this policy at any time without notice.",
          marks: ["By using our website you agree", "without notice"],
        },
      ],
      clauseIds: ["dpdp-5-1", "dpdp-6-4", "dpdpr-3", "dpdpr-14-1"],
      fix: "Add a section titled “Withdrawing your consent” with a one-click link or a named email address, and say how to ask for data to be corrected or erased.",
      method: "llm",
    },
    {
      id: "c2",
      area: "privacy",
      severity: "high",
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
      clauseIds: ["dpdp-5-1", "dpdpr-3"],
      fix: "List each type of data with its purpose, for example “Phone number: to send delivery updates”. Remove catch-all phrases.",
      method: "llm",
    },
    {
      id: "c6",
      area: "privacy",
      severity: "high",
      title: "The marketing consent box is already ticked",
      explanation:
        "At checkout, shoppers agree to marketing messages unless they notice the box and untick it. Consent has to be a clear action by the person giving it.",
      evidence: [
        {
          kind: "element",
          url: "/checkout",
          selector: "input[name=marketing]",
          snippet: '<label><input type="checkbox" name="marketing" checked> Send me offers on WhatsApp and email</label>',
          count: 1,
        },
      ],
      clauseIds: ["dpdp-6-1"],
      fix: "Leave the box unticked, and keep it separate from agreeing to the terms of sale.",
      method: "rule",
    },
    {
      id: "c5",
      area: "privacy",
      severity: "medium",
      title: "No contact person for questions about personal data",
      explanation:
        "The notice and contact page do not name anyone who answers questions about personal data. The general support inbox is listed only for orders.",
      evidence: [
        {
          kind: "absence",
          url: "/privacy-policy, /contact",
          searched: "data protection officer, grievance officer, privacy contact, email in the privacy notice",
        },
      ],
      clauseIds: ["dpdp-8-9", "dpdpr-9"],
      fix: "Publish the name or role and the email address of the person who handles privacy questions, in the privacy notice itself.",
      method: "llm",
    },
  ],
  passed: [
    { id: "c1", area: "privacy", title: "A privacy notice can be reached from the home page", clauseIds: ["dpdp-5-1"] },
  ],
  notAssessed: [
    {
      id: "c4",
      area: "privacy",
      title: "The notice explains how to complain to the Data Protection Board",
      clauseIds: ["dpdp-5-1", "dpdpr-3"],
      reason: "unclear",
    },
  ],
};
