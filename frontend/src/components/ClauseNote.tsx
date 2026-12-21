import { useId, useState } from "react";
import { Link } from "react-router-dom";
import { getClause, getLaw, formatDate } from "../lib/laws";

export function clauseCitation(clauseId: string): string {
  const clause = getClause(clauseId);
  if (!clause) return clauseId;
  return `${getLaw(clause.lawId).shortName}, ${clause.ref}`;
}

/** A margin note quoting the clause a finding relates to. */
export default function ClauseNote({ clauseId, n, full = true }: { clauseId: string; n: number; full?: boolean }) {
  const [expanded, setExpanded] = useState(false);
  const textId = useId();
  const clause = getClause(clauseId);
  if (!clause) return null;
  const law = getLaw(clause.lawId);
  return (
    <div id={`note-${clauseId}`} className="relative pl-6">
      <span aria-hidden="true" className="absolute left-0 top-0 text-[0.8rem] font-bold text-indigo">
        {n}
      </span>
      <p className="text-[0.88rem] leading-snug">
        <Link to={`/laws/${law.id}#${clause.id}`} className="font-semibold text-indigo-deep underline decoration-indigo/30 underline-offset-2 hover:decoration-indigo">
          {law.shortName}, {clause.ref}
        </Link>
        <span className="block text-ink-soft">{clause.heading}</span>
      </p>
      {full && (
        <>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            aria-controls={textId}
            className="-my-2 mt-0 inline-flex min-h-11 items-center text-[0.85rem] font-medium text-indigo-deep underline decoration-indigo/30 underline-offset-2 hover:decoration-indigo lg:hidden print:hidden"
          >
            {expanded ? "Hide clause text" : "Read clause text"}
          </button>
          <div id={textId} className={expanded ? "block" : "hidden lg:block print:block"}>
            <p className="mt-1.5 font-serif text-[0.95rem] leading-[1.55] text-ink/85">{clause.text}</p>
            <p className="mt-1.5 text-[0.75rem] text-ink-soft">Text version of {formatDate(law.versionDate)}</p>
          </div>
        </>
      )}
    </div>
  );
}
