import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useParams } from "react-router-dom";
import clsx from "clsx";
import { ExternalLink } from "lucide-react";
import { fetchLaws } from "../lib/api";
import { AREA_LABEL, LAWS, formatDate } from "../lib/laws";
import type { Law } from "../lib/types";
import NotFound from "./NotFound";

export default function Library() {
  const { lawId } = useParams();
  const { hash } = useLocation();
  const [laws, setLaws] = useState<Law[]>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchLaws().then(setLaws, () => setFailed(true));
  }, []);

  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ block: "center" });
  }, [hash, lawId, laws]);

  if (failed || !laws?.length) {
    return (
      <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
        <h1 className="text-[2.2rem] font-bold tracking-[-0.03em]">Laws</h1>
        <p role="status" className="mt-4 max-w-2xl text-ink-soft">
          {failed
            ? "The law texts could not be loaded. Check that the backend is running, then reload this page."
            : laws
              ? "No law texts are stored yet."
              : "Loading the law texts…"}
        </p>
      </div>
    );
  }

  const law = lawId ? laws.find((l) => l.id === lawId) : laws[0];
  const upcoming = LAWS.find((l) => l.id === lawId);
  if (!law && upcoming) {
    return (
      <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
        <h1 className="text-[2.2rem] font-bold tracking-[-0.03em]">{upcoming.shortName}</h1>
        <p className="mt-4 max-w-2xl text-ink-soft">
          Coming soon. This law is not checked yet, so its text is not stored.{" "}
          <Link to="/laws" className="font-semibold text-indigo-deep underline underline-offset-2">See the stored laws</Link>
        </p>
      </div>
    );
  }
  if (!law) return <NotFound what="law" />;

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8">
      <h1 className="text-[2.2rem] font-bold tracking-[-0.03em]">Laws</h1>
      <p className="mt-1 max-w-2xl text-ink-soft">
        The texts findings are checked against. Each clause is stored with the date of the version it comes from, and
        reports say which version they used.
      </p>

      <div className="mt-10 grid gap-10 md:grid-cols-[15rem_minmax(0,1fr)]">
        <nav aria-label="Laws">
          <ul className="space-y-1 md:sticky md:top-6">
            {laws.map((l) => (
              <li key={l.id}>
                <NavLink
                  to={`/laws/${l.id}`}
                  className={({ isActive }) =>
                    clsx(
                      "block rounded-md px-3 py-2",
                      isActive || (!lawId && l.id === law.id) ? "bg-indigo-wash text-indigo-deep" : "hover:bg-surface",
                    )
                  }
                >
                  <span className="block font-semibold">{l.shortName}</span>
                  <span className="block text-sm text-ink-soft">{l.jurisdiction}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <article aria-labelledby="law-title" className="min-w-0">
          <h2 id="law-title" className="text-[1.6rem] leading-tight font-bold tracking-[-0.02em]">{law.title}</h2>
          <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-5 gap-y-1.5 text-[0.95rem]">
            <dt className="text-ink-soft">Applies in</dt>
            <dd>{law.jurisdiction}</dd>
            <dt className="text-ink-soft">Text version</dt>
            <dd className="max-w-[60ch]">{formatDate(law.versionDate)}. {law.versionNote}</dd>
            <dt className="text-ink-soft">Used for</dt>
            <dd>{law.areas.map((a) => AREA_LABEL[a]).join(", ")}</dd>
          </dl>
          <a href={law.sourceUrl} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1.5 font-semibold text-indigo-deep underline decoration-indigo/30 underline-offset-4 hover:decoration-indigo">
            Official source <ExternalLink className="size-4" aria-hidden="true" />
            <span className="sr-only">(opens in a new tab)</span>
          </a>

          <h3 className="mt-10 border-b-2 border-ink pb-2 text-[1.15rem] font-bold">
            Stored clauses <span className="font-medium text-ink-soft">{law.clauses.length}</span>
          </h3>
          <ul>
            {law.clauses.map((c) => (
              <li
                key={c.id}
                id={c.id}
                className="grid scroll-mt-24 gap-x-8 gap-y-1 border-b border-rule py-5 target:bg-mark/30 sm:grid-cols-[9rem_minmax(0,1fr)]"
              >
                <div>
                  <p className="font-bold text-indigo-deep">{c.ref}</p>
                  <p className="text-sm text-ink-soft">{c.heading}</p>
                </div>
                <p className="max-w-[65ch] font-serif text-[1.05rem] leading-[1.6] whitespace-pre-line">{c.text}</p>
              </li>
            ))}
          </ul>
          <p className="mt-5 text-sm text-ink-soft">
            Schedules are not included. The official source has the full, authoritative wording.{" "}
            <Link to="/" className="font-semibold text-indigo-deep underline underline-offset-2">Check a site against this law</Link>
          </p>
        </article>
      </div>
    </div>
  );
}
