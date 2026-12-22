import { useId, useState } from "react";
import { Link } from "react-router-dom";
import { LAW_NAME } from "../lib/laws";
import { useLaws } from "../lib/useLaws";

/** Longer clauses are cut to their first lines until opened. */
const LONG_CLAUSE = 260;

/** A margin note quoting the clause a finding relates to. */
export default function ClauseNote({ clauseId, n }: { clauseId: string; n: number }) {
  const [expanded, setExpanded] = useState(false);
  const textId = useId();
  const { status, clause: findClause } = useLaws();
  const clause = findClause(clauseId);
  const isLong = clause !== undefined && clause.text.length > LONG_CLAUSE;

  return (
    <div id={`note-${clauseId}`} className="relative pl-6">
      <span aria-hidden="true" className="absolute left-0 top-0 text-[0.8rem] font-bold text-indigo">
        {n}
      </span>
      {clause ? (
        <>
          <p className="text-[0.88rem] leading-snug">
            <Link to={`/laws/${clause.lawId}#${clause.id}`} className="font-semibold text-indigo-deep underline decoration-indigo/30 underline-offset-2 hover:decoration-indigo">
              {LAW_NAME[clause.lawId]}, {clause.ref}
            </Link>
            <span className="block text-ink-soft">{clause.heading}</span>
          </p>
          <p
            id={textId}
            className={`mt-1.5 font-serif text-[0.95rem] leading-[1.55] whitespace-pre-line text-ink/85 ${expanded || !isLong ? "" : "line-clamp-6 print:line-clamp-none"}`}
          >
            {clause.text}
          </p>
          {isLong && (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              aria-expanded={expanded}
              aria-controls={textId}
              className="inline-flex min-h-11 items-center text-[0.85rem] font-medium text-indigo-deep underline decoration-indigo/30 underline-offset-2 hover:decoration-indigo print:hidden"
            >
              {expanded ? "Show less" : "Read the whole clause"}
            </button>
          )}
        </>
      ) : (
        <p className="text-[0.88rem] text-ink-soft">
          {status === "loading" ? "Loading the clause…" : `The text of clause ${clauseId} could not be loaded.`}
        </p>
      )}
    </div>
  );
}
