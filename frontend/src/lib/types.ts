export type Area = "privacy" | "cookies" | "accessibility" | "ecommerce";
export type Severity = "high" | "medium" | "low";
export type CheckMethod = "rule" | "llm";

export type LawId =
  | "dpdp-act-2023"
  | "dpdp-rules-2025"
  | "gdpr"
  | "eprivacy"
  | "wcag-22"
  | "ecom-rules-2020";

export interface Clause {
  id: string;
  lawId: LawId;
  /** How the clause is cited, e.g. "s. 6(4)" or "Art. 13(2)(a)". */
  ref: string;
  heading: string;
  /** Excerpt of the clause text as stored in the knowledge base. */
  text: string;
}

export interface Law {
  id: LawId;
  shortName: string;
  title: string;
  jurisdiction: string;
  /** Date of the text version stored in the knowledge base. */
  versionDate: string;
  versionNote: string;
  areas: Area[];
  sourceUrl: string;
  clauses: Clause[];
}

export type Evidence =
  | { kind: "text"; url: string; excerpt: string; marks: string[] }
  | { kind: "absence"; url: string; searched: string }
  | { kind: "request"; url: string; requests: { host: string; firedBeforeConsent: boolean; purpose: string }[] }
  | { kind: "element"; url: string; selector: string; snippet: string; count: number };

export interface Finding {
  id: string;
  area: Area;
  severity: Severity;
  title: string;
  /** The gap, in plain language. */
  explanation: string;
  evidence: Evidence[];
  clauseIds: string[];
  fix: string;
  method: CheckMethod;
}

export interface PassedCheck {
  id: string;
  area: Area;
  title: string;
  clauseIds: string[];
}

export type AgentId = "crawler" | "privacy" | "cookies" | "accessibility" | "ecommerce" | "report";
export type AgentStatus = "queued" | "running" | "done" | "skipped" | "failed";

export interface AgentRun {
  agent: AgentId;
  status: AgentStatus;
  note?: string;
}

export interface LogLine {
  at: number;
  agent: AgentId | "orchestrator";
  text: string;
}

export type ScanStatus = "running" | "complete" | "failed";

export interface Scan {
  id: string;
  url: string;
  lawIds: LawId[];
  startedAt: number;
  finishedAt?: number;
  status: ScanStatus;
  agents: AgentRun[];
  log: LogLine[];
  pagesVisited: string[];
  findings: Finding[];
  passed: PassedCheck[];
  isSample?: boolean;
}
