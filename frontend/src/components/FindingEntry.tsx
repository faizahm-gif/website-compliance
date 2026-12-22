import { useId } from "react";
import clsx from "clsx";
import { ChevronDown } from "lucide-react";
import type { Finding } from "../lib/types";
import { useLaws } from "../lib/useLaws";
import EvidenceBlock from "./Evidence";
import ClauseNote from "./ClauseNote";
import { SEVERITY_BG, SeverityTag } from "./Severity";

const METHOD_LABEL = {
  rule: "Found by an automated rule check",
  llm: "Found by AI reading the page text against the clauses. Worth a human check",
};

interface Props {
  finding: Finding;
  open: boolean;
  onToggle?: () => void;
  /** Animate the highlighter strokes when first shown. */
  drawMarks?: boolean;
}

/**
 * One finding, laid out like an annotated statute: the gap and its evidence in
 * the body, the clauses it relates to in the margin, linked by note numbers.
 */
export default function FindingEntry({ finding, open, onToggle, drawMarks = false }: Props) {
  const { cite } = useLaws();
  const panelId = useId();
  const headingId = useId();

  return (
    <article aria-labelledby={headingId} className="relative grid grid-cols-[4px_1fr] gap-x-5 border-b border-rule py-6 last:border-0 sm:gap-x-7">
      <div aria-hidden="true" className={clsx("rounded-full", SEVERITY_BG[finding.severity])} />

      <div className="grid gap-x-10 gap-y-5 lg:grid-cols-[minmax(0,1fr)_17.5rem] lg:grid-rows-[auto_1fr]">
        <header className="min-w-0">
          <div className="mb-1.5">
            <SeverityTag severity={finding.severity} />
          </div>
          <h3 id={headingId} className="text-[1.2rem] font-semibold leading-snug tracking-[-0.01em] text-balance">
            {onToggle ? (
              <button
                type="button"
                onClick={onToggle}
                aria-expanded={open}
                aria-controls={panelId}
                className="group flex w-full items-start justify-between gap-4 rounded-sm text-left"
              >
                <span>{finding.title}</span>
                <ChevronDown
                  aria-hidden="true"
                  className={clsx("mt-1 size-5 shrink-0 text-ink-soft transition-transform group-hover:text-ink", open && "rotate-180")}
                />
              </button>
            ) : (
              finding.title
            )}
          </h3>
          {!open && (
            <p className="mt-1.5 text-[0.9rem] text-ink-soft">
              Relates to {finding.clauseIds.map(cite).join("; ")}
            </p>
          )}
        </header>

        {open && (
          <>
            <div id={panelId} className="min-w-0 space-y-5 lg:col-start-1">
              <p className="max-w-[62ch] text-[1.02rem] leading-relaxed">
                {finding.explanation}
                {finding.clauseIds.map((id, i) => (
                  <a key={id} href={`#note-${id}`} className="ml-0.5 align-super text-[0.7rem] font-bold text-indigo no-underline">
                    <span className="sr-only">See clause </span>
                    {i + 1}
                  </a>
                ))}
              </p>

              <section aria-label="Evidence" className="max-w-[66ch] space-y-4">
                {finding.evidence.map((ev, i) => (
                  <EvidenceBlock key={i} evidence={ev} draw={drawMarks} />
                ))}
              </section>

              <section className="max-w-[62ch] rounded-md bg-indigo-wash/70 px-4 py-3">
                <h4 className="text-[0.85rem] font-semibold text-indigo-deep">Suggested fix</h4>
                <p className="mt-1 text-[0.97rem] leading-relaxed">{finding.fix}</p>
              </section>

              <p className="text-[0.8rem] text-ink-soft">{METHOD_LABEL[finding.method]}</p>
            </div>

            <aside
              aria-label="Clauses this finding relates to"
              className="space-y-5 border-t border-rule pt-5 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6"
            >
              {finding.clauseIds.map((id, i) => (
                <ClauseNote key={id} clauseId={id} n={i + 1} />
              ))}
            </aside>
          </>
        )}
      </div>
    </article>
  );
}
