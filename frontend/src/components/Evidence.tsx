import { Fragment } from "react";
import type { Evidence } from "../lib/types";

/** Splits text around the marked phrases and wraps each in a highlighter stroke. */
function Marked({ text, marks, draw }: { text: string; marks: string[]; draw: boolean }) {
  if (marks.length === 0) return <>{text}</>;
  const pattern = new RegExp(`(${marks.map((m) => m.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "g");
  let i = 0;
  return (
    <>
      {text.split(pattern).map((part, idx) =>
        marks.includes(part) ? (
          <mark key={idx} className="evidence-mark" data-draw={draw || undefined} style={{ ["--i" as string]: i++ }}>
            {part}
          </mark>
        ) : (
          <Fragment key={idx}>{part}</Fragment>
        ),
      )}
    </>
  );
}

function Source({ url }: { url: string }) {
  return <p className="mb-1.5 text-[0.8rem] text-ink-soft">Seen on {url}</p>;
}

export default function EvidenceBlock({ evidence, draw = false }: { evidence: Evidence; draw?: boolean }) {
  switch (evidence.kind) {
    case "text":
      return (
        <figure>
          <Source url={evidence.url} />
          <blockquote className="border-l-2 border-ink/70 pl-4 text-[1.02rem] leading-[1.65] text-ink">
            “<Marked text={evidence.excerpt} marks={evidence.marks} draw={draw} />”
          </blockquote>
        </figure>
      );
    case "absence":
      return (
        <div>
          <Source url={evidence.url} />
          <p className="text-[0.95rem] leading-relaxed text-ink">
            Not found. Searched for: <span className="text-ink-soft">{evidence.searched}</span>
          </p>
        </div>
      );
    case "element":
      return (
        <div>
          <Source url={evidence.url} />
          <p className="mb-2 text-[0.95rem] text-ink">
            {evidence.count === 1 ? "1 element" : `${evidence.count} elements`} matching{" "}
            <code className="rounded bg-paper px-1 py-0.5 text-[0.85em]">{evidence.selector}</code>, for example:
          </p>
          <pre className="overflow-x-auto rounded-md bg-code px-4 py-3 text-[0.82rem] leading-relaxed text-white/90">
            <code>{evidence.snippet}</code>
          </pre>
        </div>
      );
    case "request":
      return (
        <div>
          <Source url={evidence.url} />
          <table className="w-full text-left text-[0.92rem]">
            <caption className="sr-only">Third-party requests on first page load</caption>
            <thead>
              <tr className="border-b border-rule text-[0.8rem] text-ink-soft">
                <th scope="col" className="py-1.5 pr-4 font-medium">Host</th>
                <th scope="col" className="py-1.5 pr-4 font-medium">Used for</th>
                <th scope="col" className="py-1.5 font-medium">Before consent</th>
              </tr>
            </thead>
            <tbody>
              {evidence.requests.map((r) => (
                <tr key={r.host} className="border-b border-rule/70 last:border-0">
                  <td className="py-1.5 pr-4 break-all">{r.host}</td>
                  <td className="py-1.5 pr-4 text-ink-soft">{r.purpose}</td>
                  <td className="py-1.5">
                    {r.firedBeforeConsent ? (
                      <mark className="evidence-mark font-semibold">Yes</mark>
                    ) : (
                      <span className="text-ink-soft">No</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
  }
}
