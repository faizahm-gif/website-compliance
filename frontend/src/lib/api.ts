/*
 * Backend API. The laws are real. Scans are still a mock that runs in the browser
 * with timed steps until the backend can run them. Keep the exported function
 * signatures when swapping in real fetch calls to /api.
 */
import { getClause, getLaw } from "./laws";
import { SAMPLE_FINDINGS, SAMPLE_NOT_ASSESSED, SAMPLE_PAGES, SAMPLE_PASSED, SAMPLE_URL, DEFAULT_LAWS } from "./sample";
import type { AgentId, AgentRun, Area, Finding, Law, LawId, LogLine, NotAssessedCheck, Scan } from "./types";

export async function fetchLaws(): Promise<Law[]> {
  const response = await fetch("/api/laws");
  if (!response.ok) throw new Error(`GET /api/laws returned ${response.status}`);
  return response.json();
}

const STORAGE_KEY = "anupalan.scans.v1";
const CHECKER_AREA: Partial<Record<AgentId, Area>> = {
  privacy: "privacy",
  cookies: "cookies",
  accessibility: "accessibility",
  ecommerce: "ecommerce",
};

type Listener = (scan: Scan) => void;
const listeners = new Map<string, Set<Listener>>();
const scans = new Map<string, Scan>(load().map((s) => [s.id, s]));

function load(): Scan[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const saved: Scan[] = raw ? JSON.parse(raw) : [];
    // Scans saved before the contract had this list don't include it.
    return saved.map((s) => ({ ...s, notAssessed: s.notAssessed ?? [] }));
  } catch {
    return [];
  }
}

function persist() {
  const finished = [...scans.values()].filter((s) => s.status !== "running" && !s.isSample);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(finished));
}

function emit(scan: Scan) {
  listeners.get(scan.id)?.forEach((fn) => fn(scan));
}

function update(id: string, change: (s: Scan) => Partial<Scan>) {
  const current = scans.get(id);
  if (!current) return;
  const next = { ...current, ...change(current) };
  scans.set(id, next);
  emit(next);
  if (next.status !== "running") persist();
}

function setAgent(id: string, agent: AgentId, status: AgentRun["status"], note?: string) {
  update(id, (s) => ({
    agents: s.agents.map((a) => (a.agent === agent ? { ...a, status, note: note ?? a.note } : a)),
  }));
}

function log(id: string, agent: LogLine["agent"], text: string) {
  update(id, (s) => ({ log: [...s.log, { at: Date.now(), agent, text }] }));
}

export function normaliseUrl(input: string): string | null {
  const trimmed = input.trim();
  if (!trimmed) return null;
  try {
    const url = new URL(/^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`);
    if (!url.hostname.includes(".")) return null;
    return url.origin + (url.pathname === "/" ? "" : url.pathname);
  } catch {
    return null;
  }
}

/** Areas covered by the selected laws decide which checker agents run. */
export function coveredAreas(lawIds: LawId[]): Set<Area> {
  return new Set(lawIds.flatMap((id) => getLaw(id).areas));
}

/** Citation required: a result is kept only if one of its clauses is in a selected law. */
function citedIn<T extends Finding | NotAssessedCheck>(lawIds: LawId[], results: T[]): T[] {
  return results.flatMap((result) => {
    const [first, ...rest] = result.clauseIds.filter((id) => lawIds.includes(clauseLaw(id)));
    return first ? [{ ...result, clauseIds: [first, ...rest] }] : [];
  });
}

function clauseLaw(clauseId: string): LawId {
  const clause = getClause(clauseId);
  if (!clause) throw new Error(`Unknown clause: ${clauseId}`);
  return clause.lawId;
}

export function startScan(url: string, lawIds: LawId[]): string {
  const id = Math.random().toString(36).slice(2, 10);
  const areas = coveredAreas(lawIds);
  const agents: AgentRun[] = (["crawler", "privacy", "cookies", "accessibility", "ecommerce", "report"] as AgentId[]).map(
    (agent) => {
      const area = CHECKER_AREA[agent];
      if (area && !areas.has(area)) return { agent, status: "skipped", note: "No selected rule covers this area" };
      return { agent, status: "queued" };
    },
  );
  scans.set(id, {
    id,
    url,
    lawIds,
    startedAt: Date.now(),
    status: "running",
    agents,
    log: [],
    pagesVisited: [],
    findings: [],
    passed: [],
    notAssessed: [],
  });
  simulate(id, lawIds);
  return id;
}

function simulate(id: string, lawIds: LawId[]) {
  const steps: [number, () => void][] = [];
  let t = 300;
  const at = (delay: number, fn: () => void) => {
    t += delay;
    steps.push([t, fn]);
  };

  at(0, () => {
    setAgent(id, "crawler", "running");
    log(id, "crawler", "Read robots.txt: crawling allowed, /admin excluded");
  });
  for (const page of SAMPLE_PAGES) {
    at(380, () => {
      update(id, (s) => ({ pagesVisited: [...s.pagesVisited, page] }));
      log(id, "crawler", `Visited ${page}`);
    });
  }
  at(400, () => {
    setAgent(id, "crawler", "done", `${SAMPLE_PAGES.length} pages, 31 cookies, 112 requests`);
    log(id, "crawler", "Saved text, cookies, scripts and forms as evidence");
  });

  const scan = scans.get(id)!;
  const willRun = (a: AgentId) => scan.agents.find((r) => r.agent === a)?.status === "queued";
  at(300, () => {
    if (willRun("ecommerce")) log(id, "orchestrator", "Cart and checkout found, so this is a shop. Adding e-commerce checks");
    const running = scan.agents.filter((a) => CHECKER_AREA[a.agent] && willRun(a.agent)).map((a) => a.agent);
    log(id, "orchestrator", `Running ${running.length} checkers in parallel`);
    running.forEach((a) => setAgent(id, a, "running"));
  });

  const findings = citedIn(lawIds, SAMPLE_FINDINGS);
  const count = (area: Area) => findings.filter((f) => f.area === area).length;
  const script: [AgentId, string[]][] = [
    ["cookies", ["Compared requests before and after the banner", "Matched 3 hosts to a tracker list"]],
    ["accessibility", ["Ran axe-core on 8 pages", "Grouped 39 nodes into rules"]],
    ["ecommerce", ["Looked for seller details, refund terms and grievance officer"]],
    ["privacy", ["Retrieved 9 clauses for notice, consent and rights", "Read the privacy policy against each clause"]],
  ];
  for (const [agent, lines] of script) {
    if (!willRun(agent)) continue;
    for (const line of lines) at(520, () => log(id, agent, line));
    const n = count(CHECKER_AREA[agent]!);
    at(260, () => setAgent(id, agent, "done", n === 0 ? "No potential issues" : `${n} potential issue${n === 1 ? "" : "s"}`));
  }

  at(400, () => {
    setAgent(id, "report", "running");
    log(id, "report", "Merging findings and attaching clause citations");
  });
  at(900, () => {
    const areas = coveredAreas(lawIds);
    setAgent(id, "report", "done", `${findings.length} findings, every one cited`);
    update(id, () => ({
      status: "complete",
      finishedAt: Date.now(),
      findings,
      passed: SAMPLE_PASSED.filter((p) => areas.has(p.area)),
      notAssessed: citedIn(lawIds, SAMPLE_NOT_ASSESSED),
    }));
  });

  for (const [delay, fn] of steps) setTimeout(fn, delay);
}

export function getScan(id: string): Scan | undefined {
  if (id === "sample") return sampleScan();
  return scans.get(id);
}

export function listScans(): Scan[] {
  return [...scans.values()].sort((a, b) => b.startedAt - a.startedAt);
}

export function deleteScan(id: string) {
  scans.delete(id);
  persist();
}

export function subscribe(id: string, fn: Listener): () => void {
  let set = listeners.get(id);
  if (!set) listeners.set(id, (set = new Set()));
  set.add(fn);
  return () => set.delete(fn);
}

let sample: Scan | undefined;
function sampleScan(): Scan {
  if (sample) return sample;
  const started = Date.parse("2026-12-18T10:42:00+05:30");
  sample = {
    id: "sample",
    url: SAMPLE_URL,
    lawIds: [...DEFAULT_LAWS, "gdpr"],
    startedAt: started,
    finishedAt: started + 94_000,
    status: "complete",
    agents: (["crawler", "privacy", "cookies", "accessibility", "ecommerce", "report"] as AgentId[]).map((agent) => ({
      agent,
      status: "done",
    })),
    log: [],
    pagesVisited: SAMPLE_PAGES,
    findings: SAMPLE_FINDINGS,
    passed: SAMPLE_PASSED,
    notAssessed: SAMPLE_NOT_ASSESSED,
    isSample: true,
  };
  return sample;
}
