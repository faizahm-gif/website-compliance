import { useEffect, useRef } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import clsx from "clsx";
import { Check, Minus, X } from "lucide-react";
import Message from "../components/Message";
import type { AgentId, AgentRun, LogLine, Scan } from "../lib/types";
import { hostOf } from "../lib/url";
import { usePageTitle } from "../lib/usePageTitle";
import { useScan } from "../lib/useScan";
import NotFound from "./NotFound";

const AGENT_NAME: Record<LogLine["agent"], string> = {
  crawler: "Crawler",
  orchestrator: "Orchestrator",
  privacy: "Data protection",
  cookies: "Cookies and tracking",
  accessibility: "Accessibility",
  ecommerce: "E-commerce",
  report: "Report",
};

const CHECKERS: AgentId[] = ["privacy", "cookies", "accessibility", "ecommerce"];

function StatusDot({ status }: { status: AgentRun["status"] }) {
  const base = "grid size-6 shrink-0 place-items-center rounded-full";
  switch (status) {
    case "done":
      return <span className={clsx(base, "bg-indigo text-white")}><Check className="size-3.5" strokeWidth={3} aria-hidden="true" /></span>;
    case "running":
      return (
        <span className={clsx(base, "border-2 border-indigo")}>
          <span className="size-2 animate-pulse rounded-full bg-indigo" />
        </span>
      );
    case "skipped":
      return <span className={clsx(base, "bg-rule text-ink-soft")}><Minus className="size-3.5" aria-hidden="true" /></span>;
    case "failed":
      return <span className={clsx(base, "bg-high text-white")}><X className="size-3.5" aria-hidden="true" /></span>;
    default:
      return <span className={clsx(base, "border-2 border-rule")} />;
  }
}

const STATUS_WORD: Record<AgentRun["status"], string> = {
  queued: "Waiting",
  running: "Working",
  done: "Done",
  skipped: "Skipped",
  failed: "Failed",
};

function AgentLine({ run }: { run: AgentRun }) {
  return (
    <div className="flex items-start gap-3">
      <StatusDot status={run.status} />
      <div className="min-w-0 pt-0.5">
        <p className={clsx("font-semibold leading-tight", run.status === "skipped" && "text-ink-soft")}>
          {AGENT_NAME[run.agent]}
          <span className="sr-only">: {STATUS_WORD[run.status]}</span>
        </p>
        <p className="mt-0.5 text-sm text-ink-soft">{run.note ?? STATUS_WORD[run.status]}</p>
      </div>
    </div>
  );
}

export default function ScanProgress() {
  const { id = "" } = useParams();
  const state = useScan(id);

  switch (state.status) {
    case "loading":
      return <Message title="Loading the scan…" />;
    case "missing":
      return <NotFound what="scan" />;
    case "failed":
      return <Message title="The scan could not be loaded">{state.message}</Message>;
    case "ready":
      if (state.scan.isSample) return <Navigate to="/scans/sample/report" replace />;
      return <Progress scan={state.scan} connectionLost={state.connectionLost} />;
  }
}

function Progress({ scan, connectionLost }: { scan: Scan; connectionLost: boolean }) {
  const log = useRef<HTMLOListElement>(null);
  useEffect(() => {
    // Scroll the log itself, not the page.
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [scan.log.length]);

  const run = (a: AgentId) => scan.agents.find((r) => r.agent === a)!;
  const done = scan.status === "complete";
  const failed = scan.status === "failed";
  const host = hostOf(scan.url);
  const heading = done ? "Scanned" : failed ? "Could not finish scanning" : "Scanning";
  usePageTitle(`${heading} ${host}`);
  const stages: { title: string; agents: AgentId[] }[] = [
    { title: "Collect evidence", agents: ["crawler"] },
    { title: "Check each area", agents: CHECKERS },
    { title: "Write the report", agents: ["report"] },
  ];

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
      <h1 className="text-[clamp(1.8rem,4vw,2.6rem)] leading-tight font-bold tracking-[-0.03em] break-words">
        <span className="font-medium text-ink-soft">{heading} </span>
        {host}
      </h1>

      <div className="mt-10 grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <section aria-labelledby="stages-heading">
          <h2 id="stages-heading" className="sr-only">Progress</h2>
          <ol className="space-y-8">
            {stages.map((stage, i) => (
              <li key={stage.title} className="grid grid-cols-[2rem_1fr] gap-x-3">
                <span className="text-[1.5rem] leading-none font-bold text-indigo/30" aria-hidden="true">{i + 1}</span>
                <div>
                  <h3 className="text-[1.1rem] font-semibold">{stage.title}</h3>
                  <div className={clsx("mt-3 grid gap-4", stage.agents.length > 1 && "sm:grid-cols-2")}>
                    {stage.agents.map((a) => (
                      <AgentLine key={a} run={run(a)} />
                    ))}
                  </div>
                </div>
              </li>
            ))}
          </ol>

          <div aria-live="polite" className="mt-10">
            {connectionLost && scan.status === "running" && (
              <p className="rounded-xl border border-dashed border-ink/30 px-6 py-4 text-ink-soft">
                The connection to the backend was lost. Trying again. The scan may still be running.
              </p>
            )}
            {failed && (
              <div className="rounded-xl border-2 border-high/40 bg-surface px-6 py-5">
                <p className="text-[1.15rem] font-semibold">This scan stopped before it finished, so there is no report.</p>
                <p className="mt-1.5 text-ink-soft">{scan.log.at(-1)?.text}. This says nothing about the website.</p>
                <Link to="/" className="mt-4 inline-block rounded-lg bg-ink px-5 py-3 font-semibold text-white transition-colors hover:bg-indigo-deep">
                  Start a new scan
                </Link>
              </div>
            )}
            {done && (
              <div className="rounded-xl bg-indigo-wash px-6 py-5">
                <p className="text-[1.15rem] font-semibold">
                  {scan.findings.length === 0
                    ? "No potential issues found."
                    : `${scan.findings.length} potential issue${scan.findings.length === 1 ? "" : "s"} found, each tied to a clause.`}
                </p>
                {scan.notAssessed.length > 0 && (
                  <p className="mt-1.5 text-ink-soft">
                    {scan.notAssessed.length} check{scan.notAssessed.length === 1 ? " needs" : "s need"} human review.
                  </p>
                )}
                <Link
                  to={`/scans/${scan.id}/report`}
                  className="mt-4 inline-block rounded-lg bg-ink px-5 py-3 font-semibold text-white transition-colors hover:bg-indigo-deep"
                >
                  Read the report
                </Link>
              </div>
            )}
          </div>
        </section>

        <section aria-labelledby="log-heading" className="min-w-0">
          <h2 id="log-heading" className="text-[1.1rem] font-semibold">What the agents are doing</h2>
          <ol ref={log} className="mt-3 max-h-[28rem] overflow-y-auto rounded-xl border border-rule bg-surface p-2 text-[0.93rem]">
            {scan.log.length === 0 && <li className="px-3 py-2 text-ink-soft">Starting…</li>}
            {scan.log.map((line, i) => (
              <li key={i} className="grid grid-cols-[8.5rem_1fr] gap-3 rounded-md px-3 py-1.5 odd:bg-paper/70 max-sm:grid-cols-1 max-sm:gap-0">
                <span className="font-medium text-indigo-deep">{AGENT_NAME[line.agent]}</span>
                <span className="text-ink">{line.text}</span>
              </li>
            ))}
          </ol>
          <p className="mt-3 text-sm text-ink-soft">
            {scan.pagesVisited.length} of up to 10 pages visited
          </p>
        </section>
      </div>
    </div>
  );
}
