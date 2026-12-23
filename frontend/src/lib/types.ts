// Generated from backend/src/anupalan/contract.py by `npm run gen:types`. Do not edit.

export type AgentId = "crawler" | "privacy" | "cookies" | "accessibility" | "ecommerce" | "report";
export type AgentStatus = "queued" | "running" | "done" | "skipped" | "failed";
export type Area = "privacy" | "cookies" | "accessibility" | "ecommerce";
export type CheckMethod = "rule" | "llm";
export type LawId = "dpdp-act-2023" | "dpdp-rules-2025" | "gdpr" | "eprivacy" | "wcag-22" | "ecom-rules-2020";
export type Evidence = TextEvidence | AbsenceEvidence | RequestEvidence | ElementEvidence;
export type Severity = "high" | "medium" | "low";
export type NotAssessedReason = "unclear" | "language" | "robots" | "unreachable" | "model";
export type ScanStatus = "running" | "complete" | "failed";

export interface AbsenceEvidence {
  kind: "absence";
  url: string;
  searched: string;
}
export interface AgentRun {
  agent: AgentId;
  status: AgentStatus;
  note?: string;
}
export interface Clause {
  id: string;
  lawId: LawId;
  /**
   * How the clause is cited, e.g. "s. 6(4)" or "Art. 13(2)(a)".
   */
  ref: string;
  heading: string;
  /**
   * Excerpt of the clause text as stored in the knowledge base.
   */
  text: string;
}
export interface ElementEvidence {
  kind: "element";
  url: string;
  selector: string;
  snippet: string;
  count: number;
}
export interface TextEvidence {
  kind: "text";
  url: string;
  excerpt: string;
  /**
   * Substrings of the excerpt to highlight. Each appears in it word for word.
   */
  marks: string[];
}
export interface RequestEvidence {
  kind: "request";
  url: string;
  requests: ObservedRequest[];
}
export interface ObservedRequest {
  host: string;
  firedBeforeConsent: boolean;
  purpose: string;
}
export interface Finding {
  id: string;
  area: Area;
  severity: Severity;
  title: string;
  /**
   * The gap, in plain language.
   */
  explanation: string;
  evidence: Evidence[];
  /**
   * Citation required: at least one clause.
   *
   * @minItems 1
   */
  clauseIds: [string, ...string[]];
  fix: string;
  method: CheckMethod;
}
export interface Law {
  id: LawId;
  shortName: string;
  title: string;
  jurisdiction: string;
  /**
   * Date of the text version stored in the knowledge base.
   */
  versionDate: string;
  versionNote: string;
  areas: Area[];
  sourceUrl: string;
  clauses: Clause[];
}
export interface LogLine {
  /**
   * Unix time in milliseconds.
   */
  at: number;
  agent: AgentId | "orchestrator";
  text: string;
}
/**
 * A check with no verdict. Shown as "needs human review", never as a violation.
 */
export interface NotAssessedCheck {
  id: string;
  area: Area;
  title: string;
  clauseIds: string[];
  reason: NotAssessedReason;
}
export interface PassedCheck {
  id: string;
  area: Area;
  title: string;
  clauseIds: string[];
  evidence?: Evidence[];
}
export interface Scan {
  id: string;
  url: string;
  lawIds: LawId[];
  /**
   * Unix time in milliseconds.
   */
  startedAt: number;
  /**
   * Unix time in milliseconds.
   */
  finishedAt?: number;
  status: ScanStatus;
  agents: AgentRun[];
  log: LogLine[];
  pagesVisited: string[];
  findings: Finding[];
  passed: PassedCheck[];
  notAssessed: NotAssessedCheck[];
  isSample?: boolean;
}
export interface ScanCreated {
  id: string;
}
export interface ScanRequest {
  url: string;
  lawIds: LawId[];
}
