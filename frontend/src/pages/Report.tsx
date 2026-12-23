import { useMemo, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import clsx from "clsx";
import { Check, CircleHelp, Download, Printer } from "lucide-react";
import { AREA_LABEL, AREA_ORDER, LAW_NAME, formatDate } from "../lib/laws";
import { hostOf } from "../lib/url";
import { useLaws } from "../lib/useLaws";
import { usePageTitle } from "../lib/usePageTitle";
import { useScan } from "../lib/useScan";
import type { Finding, Law, NotAssessedReason, Scan, Severity } from "../lib/types";
import EvidenceBlock from "../components/Evidence";
import FindingEntry from "../components/FindingEntry";
import DutiesStart from "../components/DutiesStart";
import Message from "../components/Message";
import { SEVERITIES, SEVERITY_BG, SEVERITY_LABEL, SeverityIcon } from "../components/Severity";
import NotFound from "./NotFound";

const NOT_ASSESSED_REASON: Record<NotAssessedReason, string> = {
  unclear: "The evidence did not give a clear answer.",
  language: "Not all of the policy is in English, so its text could not be fully assessed.",
  robots: "The site's robots.txt does not allow the pages this check needs.",
  unreachable: "The pages this check needs could not be read.",
};

function exportJson(scan: Scan, laws: Law[], cite: (clauseId: string) => string) {
  const citations = (c: { clauseIds: string[] }) => c.clauseIds.map(cite);
  const report = {
    url: scan.url,
    scannedAt: new Date(scan.startedAt).toISOString(),
    laws: laws
      .filter((law) => scan.lawIds.includes(law.id))
      .map((law) => ({ id: law.id, name: law.title, version: law.versionDate, versionNote: law.versionNote })),
    findings: scan.findings.map((f) => ({ ...f, citations: citations(f) })),
    passed: scan.passed.map((c) => ({ ...c, citations: citations(c) })),
    notAssessed: scan.notAssessed.map((c) => ({ ...c, citations: citations(c) })),
    disclaimer: "Potential issues from externally observable evidence. Not legal advice.",
  };
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `anupalan-${hostOf(scan.url)}-${new Date(scan.startedAt).toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

function SeverityBar({ findings }: { findings: Finding[] }) {
  const total = findings.length;
  return (
    <div className="flex h-2.5 overflow-hidden rounded-full bg-rule" aria-hidden="true">
      {SEVERITIES.map((s) => {
        const n = findings.filter((f) => f.severity === s).length;
        return n ? <div key={s} className={clsx(SEVERITY_BG[s], "border-r-2 border-surface last:border-0")} style={{ width: `${(n / total) * 100}%` }} /> : null;
      })}
    </div>
  );
}

export default function Report() {
  const { id = "" } = useParams();
  const state = useScan(id);

  switch (state.status) {
    case "loading":
      return <Message title="Loading the report…" />;
    case "missing":
      return <NotFound what="scan" />;
    case "failed":
      return <Message title="The report could not be loaded">{state.message}</Message>;
    case "ready":
      if (state.scan.status !== "complete") return <Navigate to={`/scans/${state.scan.id}`} replace />;
      return <ReportPage scan={state.scan} />;
  }
}

function ReportPage({ scan }: { scan: Scan }) {
  const { status: lawsStatus, laws, cite } = useLaws();
  usePageTitle(`Report for ${hostOf(scan.url)}`);
  const [shown, setShown] = useState<Set<Severity>>(new Set(SEVERITIES));
  const [open, setOpen] = useState<Set<string>>(() => new Set(scan.findings.slice(0, 1).map((f) => f.id)));

  const visible = useMemo(() => scan.findings.filter((f) => shown.has(f.severity)), [scan, shown]);

  const counts = Object.fromEntries(SEVERITIES.map((s) => [s, scan.findings.filter((f) => f.severity === s).length])) as Record<Severity, number>;
  const allOpen = visible.length > 0 && visible.every((f) => open.has(f.id));

  const toggleSeverity = (s: Severity) =>
    setShown((prev) => {
      const next = new Set(prev);
      if (next.has(s)) next.delete(s);
      else next.add(s);
      return next;
    });
  const toggleOpen = (fid: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(fid)) next.delete(fid);
      else next.add(fid);
      return next;
    });

  const toReview = scan.notAssessed.length;
  const modelFailed = scan.agents.some((a) => a.agent === "privacy" && a.status === "failed");
  const issues =
    scan.findings.length === 0
      ? "No potential issues found."
      : `${scan.findings.length} potential issue${scan.findings.length === 1 ? "" : "s"}: ${SEVERITIES.filter((s) => counts[s]).map((s) => `${counts[s]} ${s}`).join(", ")}.`;
  const summary = toReview ? `${issues} ${toReview} check${toReview === 1 ? " needs" : "s need"} human review.` : issues;

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
      {scan.isSample && (
        <p className="mb-8 rounded-lg border border-dashed border-ink/30 px-4 py-3 text-[0.95rem] text-ink-soft">
          This is a sample report for a fictional shop, so you can see what a scan produces.{" "}
          <Link to="/" className="font-semibold text-indigo-deep underline underline-offset-2">Scan your own site</Link>
        </p>
      )}

      <header className="grid gap-x-12 gap-y-6 lg:grid-cols-[minmax(0,1fr)_23rem]">
        <div className="min-w-0">
          <h1 className="text-[clamp(1.9rem,4.2vw,2.8rem)] leading-tight font-bold tracking-[-0.03em] break-words">{hostOf(scan.url)}</h1>
          <p className="mt-5 max-w-[34ch] text-[1.4rem] leading-snug font-semibold tracking-[-0.01em]">{summary}</p>
          {scan.findings.length > 0 && (
            <div className="mt-4 max-w-md">
              <SeverityBar findings={scan.findings} />
            </div>
          )}
        </div>
        <dl className="grid grid-cols-[auto_1fr] content-start gap-x-4 gap-y-2 text-[0.93rem] lg:border-l lg:border-rule lg:pl-6">
          <dt className="text-ink-soft">Scanned</dt>
          <dd>{formatDate(scan.startedAt)}</dd>
          <dt className="text-ink-soft">Pages</dt>
          <dd>{scan.pagesVisited.length} public page{scan.pagesVisited.length === 1 ? "" : "s"}</dd>
          <dt className="text-ink-soft">Laws</dt>
          <dd>
            <ul className="grid grid-cols-[auto_auto] justify-start gap-x-4 gap-y-0.5">
              {scan.lawIds.map((lid) => {
                const law = laws.find((l) => l.id === lid);
                return (
                  <li key={lid} className="col-span-2 grid grid-cols-subgrid">
                    <Link to={`/laws/${lid}`} className="whitespace-nowrap hover:underline">{LAW_NAME[lid]}</Link>
                    {law && (
                      <span className="whitespace-nowrap text-ink-soft">
                        <span className="sr-only">text of </span>
                        {formatDate(law.versionDate)}
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </dd>
        </dl>
      </header>

      <div className="mt-8">
        <DutiesStart />
      </div>

      <div className="sticky top-0 z-10 -mx-5 mt-10 border-y border-rule bg-paper/95 px-5 py-3 backdrop-blur sm:-mx-8 sm:px-8 print:hidden">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <fieldset className="flex flex-wrap items-center gap-2">
            <legend className="sr-only">Show severities</legend>
            {SEVERITIES.map((s) => (
              <label
                key={s}
                className={clsx(
                  "flex cursor-pointer items-center gap-2 rounded-md border px-3 py-1.5 text-sm font-medium select-none has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-indigo",
                  shown.has(s) ? "border-ink/40 bg-surface text-ink" : "border-transparent text-ink-soft line-through",
                )}
              >
                <input type="checkbox" className="sr-only" checked={shown.has(s)} onChange={() => toggleSeverity(s)} />
                <SeverityIcon severity={s} />
                {SEVERITY_LABEL[s]} <span className="text-ink-soft">{counts[s]}</span>
              </label>
            ))}
          </fieldset>
          <div className="flex flex-wrap items-center gap-1">
            <button
              type="button"
              onClick={() => setOpen(allOpen ? new Set() : new Set(visible.map((f) => f.id)))}
              className="rounded-md px-3 py-1.5 text-sm font-medium text-ink-soft hover:bg-surface hover:text-ink"
            >
              {allOpen ? "Collapse all" : "Expand all"}
            </button>
            <button type="button" onClick={() => window.print()} className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium text-ink-soft hover:bg-surface hover:text-ink">
              <Printer className="size-4" aria-hidden="true" /> Print
            </button>
            <button type="button" onClick={() => exportJson(scan, laws, cite)} disabled={lawsStatus !== "ready"} className="disabled:opacity-50 flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium text-ink-soft hover:bg-surface hover:text-ink">
              <Download className="size-4" aria-hidden="true" /> Download JSON
            </button>
          </div>
        </div>
      </div>

      {visible.length === 0 && scan.findings.length > 0 && (
        <p className="mt-10 text-ink-soft">All severities are hidden. Turn one back on to see its findings.</p>
      )}

      {AREA_ORDER.map((area) => {
        const items = visible.filter((f) => f.area === area);
        if (!items.length) return null;
        return (
          <section key={area} aria-labelledby={`area-${area}`} className="mt-12">
            <h2 id={`area-${area}`} className="flex items-baseline gap-3 border-b-2 border-ink pb-2 text-[1.45rem] font-bold tracking-[-0.02em]">
              {AREA_LABEL[area]}
              <span className="text-base font-medium text-ink-soft">{items.length}</span>
            </h2>
            <div className="bg-surface px-5 sm:px-7">
              {items.map((f) => (
                <FindingEntry key={f.id} finding={f} open={open.has(f.id)} onToggle={() => toggleOpen(f.id)} />
              ))}
            </div>
          </section>
        );
      })}

      {toReview > 0 && (
        <section aria-labelledby="review-heading" className="mt-16">
          <h2 id="review-heading" className="text-[1.2rem] font-bold">Needs human review</h2>
          <p className="mt-1.5 max-w-[60ch] text-ink-soft">
            The scan could not decide these checks. They are not counted as potential issues.
          </p>
          {modelFailed && (
            <p className="mt-4 max-w-[60ch] rounded-lg border border-dashed border-ink/30 px-4 py-3">
              The language model stopped working during this scan, so some of these checks were not carried out. This says
              nothing about the website. Make sure the model is running, then scan again.
            </p>
          )}
          <ul className="mt-4 space-y-3">
            {scan.notAssessed.map((c) => (
              <li key={c.id} className="flex gap-3">
                <CircleHelp className="mt-0.5 size-5 shrink-0 text-ink-soft" aria-hidden="true" />
                <div>
                  <p>{c.title}</p>
                  <p className="text-sm text-ink-soft">{NOT_ASSESSED_REASON[c.reason]}</p>
                  {c.clauseIds.length > 0 && <p className="text-sm text-ink-soft">{c.clauseIds.map(cite).join("; ")}</p>}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="mt-16 grid gap-12 md:grid-cols-2">
        <section aria-labelledby="passed-heading">
          <h2 id="passed-heading" className="text-[1.2rem] font-bold">Checks that passed</h2>
          {scan.passed.length === 0 ? (
            <p className="mt-3 text-ink-soft">None.</p>
          ) : (
            <ul className="mt-3 space-y-2.5">
              {scan.passed.map((p) => (
                <li key={p.id} className="flex gap-3">
                  <Check className="mt-0.5 size-5 shrink-0 text-pass" aria-hidden="true" />
                  <div>
                    <p>{p.title}</p>
                    {p.clauseIds.length > 0 && <p className="text-sm text-ink-soft">{p.clauseIds.map(cite).join("; ")}</p>}
                    {!!p.evidence?.length && (
                      <div className="mt-3 space-y-3">
                        {p.evidence.map((e, i) => (
                          <EvidenceBlock key={i} evidence={e} />
                        ))}
                      </div>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section aria-labelledby="pages-heading">
          <h2 id="pages-heading" className="text-[1.2rem] font-bold">Pages examined</h2>
          <ul className="mt-3 columns-2 gap-6 text-[0.95rem] text-ink-soft">
            {scan.pagesVisited.map((p) => (
              <li key={p} className="break-all">{p}</li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
