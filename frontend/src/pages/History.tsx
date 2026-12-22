import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trash2 } from "lucide-react";
import { forgetScan, listScans } from "../lib/api";
import { formatDate } from "../lib/laws";
import { SAMPLE_SCAN } from "../lib/sample";
import { hostOf } from "../lib/url";
import { usePageTitle } from "../lib/usePageTitle";
import type { Scan, Severity } from "../lib/types";
import { SeverityIcon } from "../components/Severity";

function Counts({ scan }: { scan: Scan }) {
  if (scan.status === "running") return <span className="text-ink-soft">Running</span>;
  if (scan.status === "failed") return <span className="text-ink-soft">Could not finish</span>;
  if (scan.findings.length === 0) {
    const toReview = scan.notAssessed.length;
    return <span className="text-ink-soft">{toReview ? `No issues found, ${toReview} to review` : "No issues"}</span>;
  }
  return (
    <span className="flex flex-wrap gap-x-3">
      {(["high", "medium", "low"] as Severity[]).map((s) => {
        const n = scan.findings.filter((f) => f.severity === s).length;
        return n ? (
          <span key={s} className="inline-flex items-center gap-1.5">
            <SeverityIcon severity={s} />
            {n} <span className="sr-only">{s}</span>
          </span>
        ) : null;
      })}
    </span>
  );
}

export default function History() {
  const [scans, setScans] = useState<Scan[]>();
  const [error, setError] = useState<string>();
  usePageTitle("Scans");

  useEffect(() => {
    listScans().then(setScans, (e: Error) => setError(e.message));
  }, []);

  const rows = [...(scans ?? []), SAMPLE_SCAN];

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[2.2rem] font-bold tracking-[-0.03em]">Scans</h1>
          <p className="mt-1 text-ink-soft">Started in this browser.</p>
        </div>
        <Link to="/" className="rounded-lg bg-ink px-5 py-2.5 font-semibold text-white hover:bg-indigo-deep">New scan</Link>
      </div>

      {error && <p role="alert" className="mt-8 font-medium text-high">Your scans could not be loaded. {error}</p>}
      {!scans && !error && <p role="status" className="mt-8 text-ink-soft">Loading your scans…</p>}
      {scans?.length === 0 && (
        <p className="mt-8 max-w-xl text-[1.02rem] leading-relaxed">
          You haven't scanned a site yet. <Link to="/" className="font-semibold text-indigo-deep underline underline-offset-2">Start a scan</Link>, or
          open the sample below to see what a report looks like.
        </p>
      )}

      <div className="mt-8 overflow-x-auto rounded-xl border border-rule bg-surface">
        <table className="w-full min-w-[40rem] text-left text-[0.95rem]">
          <thead>
            <tr className="border-b border-rule text-sm text-ink-soft">
              <th scope="col" className="px-5 py-3 font-medium">Website</th>
              <th scope="col" className="px-5 py-3 font-medium">Scanned</th>
              <th scope="col" className="px-5 py-3 font-medium">Potential issues</th>
              <th scope="col" className="w-12 px-3 py-3"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((scan) => (
              <tr key={scan.id} className="border-b border-rule last:border-0 hover:bg-paper/60">
                <td className="px-5 py-3.5">
                  <Link to={scan.status === "complete" ? `/scans/${scan.id}/report` : `/scans/${scan.id}`} className="font-semibold text-indigo-deep hover:underline">
                    {hostOf(scan.url)}
                  </Link>
                  {scan.isSample && <span className="ml-2 text-sm text-ink-soft">sample</span>}
                </td>
                <td className="px-5 py-3.5 whitespace-nowrap">{formatDate(scan.startedAt)}</td>
                <td className="px-5 py-3.5"><Counts scan={scan} /></td>
                <td className="px-3 py-3.5">
                  {!scan.isSample && (
                    <button
                      type="button"
                      onClick={() => {
                        forgetScan(scan.id);
                        setScans((all) => all?.filter((s) => s.id !== scan.id));
                      }}
                      className="rounded-md p-1.5 text-ink-soft hover:bg-paper hover:text-high"
                    >
                      <Trash2 className="size-4" aria-hidden="true" />
                      <span className="sr-only">Remove the scan of {hostOf(scan.url)} from this list</span>
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
