import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import clsx from "clsx";
import { Check } from "lucide-react";
import { AREA_LABEL, AREA_ORDER, LAWS } from "../lib/laws";
import { coveredAreas, normaliseUrl, startScan } from "../lib/api";
import { DEFAULT_LAWS, SAMPLE_FINDINGS } from "../lib/sample";
import type { LawId } from "../lib/types";
import FindingEntry from "../components/FindingEntry";

const STEPS = [
  { title: "Collect evidence", body: "A crawler visits the home, privacy, terms, contact and checkout pages and records text, cookies, scripts, network requests and forms." },
  { title: "Find the clauses", body: "For each check, the relevant clauses are retrieved from the stored text of the laws you chose, with the version date." },
  { title: "Check each area", body: "Separate checkers look at data protection, cookies, accessibility and e-commerce. Fixed rules run first; AI reads policy text only where judgment is needed." },
  { title: "Write the report", body: "Each potential issue comes with its evidence, the clause it relates to and a suggested fix. Anything without a clause to cite is left out." },
];

export default function NewScan() {
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const [lawIds, setLawIds] = useState<LawId[]>(DEFAULT_LAWS);
  const [errors, setErrors] = useState<{ url?: string; laws?: string }>({});

  const areas = useMemo(() => coveredAreas(lawIds), [lawIds]);
  const sample = SAMPLE_FINDINGS[0];

  function toggle(id: LawId) {
    setLawIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));
    setErrors((e) => ({ ...e, laws: undefined }));
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    const normalised = normaliseUrl(url);
    const next = {
      url: normalised ? undefined : "Enter a full web address, like yourshop.in",
      laws: lawIds.length ? undefined : "Choose at least one law to check against.",
    };
    setErrors(next);
    if (next.url || next.laws || !normalised) return;
    const id = startScan(normalised, LAWS.map((l) => l.id).filter((x) => lawIds.includes(x)));
    navigate(`/scans/${id}`);
  }

  return (
    <>
      <section className="mx-auto max-w-6xl px-5 pt-14 pb-16 sm:px-8 sm:pt-20">
        <form onSubmit={submit} noValidate>
          <h1 className="sr-only">Start a compliance scan</h1>
          <div className="max-w-5xl text-[clamp(2rem,5.2vw,3.6rem)] leading-[1.18] font-bold tracking-[-0.03em]">
            <label htmlFor="url" className="mr-[0.3em]">Check</label>
            <span className="inline-block w-full max-w-[13em] align-baseline">
              <input
                id="url"
                type="text"
                inputMode="url"
                autoComplete="url"
                spellCheck={false}
                placeholder="yourshop.in"
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value);
                  setErrors((x) => ({ ...x, url: undefined }));
                }}
                aria-invalid={!!errors.url}
                aria-describedby={errors.url ? "url-error" : undefined}
                className={clsx(
                  "w-full border-b-[3px] bg-transparent pb-0.5 font-bold text-indigo placeholder:text-ink/25 focus:outline-none",
                  errors.url ? "border-high" : "border-ink/80 focus:border-indigo",
                )}
              />
            </span>{" "}
            <span id="laws-label">against</span>
          </div>
          {errors.url && (
            <p id="url-error" role="alert" className="mt-3 text-[0.98rem] font-medium text-high">
              {errors.url}
            </p>
          )}

          <fieldset aria-labelledby="laws-label" aria-describedby="laws-help" className="mt-5 max-w-5xl">
            <ul className="flex flex-wrap gap-2.5">
              {LAWS.map((law) => {
                const on = lawIds.includes(law.id);
                return (
                  <li key={law.id}>
                    <label
                      className={clsx(
                        "group flex cursor-pointer items-center gap-2.5 rounded-full border-2 py-2.5 pr-5 pl-3.5 text-[clamp(1.02rem,1.6vw,1.3rem)] font-semibold tracking-[-0.01em] transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-indigo",
                        on ? "border-indigo bg-indigo text-white" : "border-dashed border-ink/30 bg-transparent text-ink-soft hover:border-ink/60 hover:text-ink",
                      )}
                    >
                      <input type="checkbox" className="sr-only" checked={on} onChange={() => toggle(law.id)} />
                      <span
                        aria-hidden="true"
                        className={clsx("grid size-5 place-items-center rounded-full", on ? "bg-mark text-indigo-deep" : "border-2 border-current")}
                      >
                        {on && <Check className="size-3" strokeWidth={3.5} />}
                      </span>
                      {law.shortName}
                      <span className="sr-only">, {law.title}, {law.jurisdiction}</span>
                    </label>
                  </li>
                );
              })}
            </ul>
            <p id="laws-help" className="mt-6 max-w-[60ch] text-[1.12rem] leading-relaxed text-ink">
              {areas.size === 0
                ? "Choose at least one law to see what will be checked."
                : `You get a list of potential issues in ${AREA_ORDER.filter((a) => areas.has(a)).map((a) => AREA_LABEL[a].toLowerCase()).join(", ").replace(/, ([^,]*)$/, " and $1")}, each with the evidence found and the clause it relates to.`}
              {areas.has("ecommerce") && <span className="text-ink-soft"> E-commerce checks run only on sites with a cart or checkout.</span>}
            </p>
            {errors.laws && (
              <p role="alert" className="mt-2 text-[0.98rem] font-medium text-high">
                {errors.laws}
              </p>
            )}
          </fieldset>

          <div className="mt-9 flex flex-wrap items-center gap-x-6 gap-y-3">
            <button
              type="submit"
              className="rounded-lg bg-ink px-6 py-3.5 text-[1.05rem] font-semibold text-white transition-colors hover:bg-indigo-deep"
            >
              Start scan
            </button>
            <p className="max-w-md text-sm leading-relaxed text-ink-soft">
              Public pages only. The crawler follows robots.txt, names itself and limits how fast it requests pages.
            </p>
          </div>
        </form>
      </section>

      <section aria-labelledby="sample-heading" className="border-y border-rule bg-surface">
        <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8">
          <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-8 gap-y-2">
            <div className="max-w-2xl">
              <h2 id="sample-heading" className="text-[1.7rem] font-bold tracking-[-0.02em]">
                Every finding names the clause it relates to
              </h2>
              <p className="mt-2 text-[1.02rem] leading-relaxed text-ink-soft">
                Here is one from a scan of a fictional craft shop. The marked words are what the checker read; the
                margin quotes the law it compared them with.
              </p>
            </div>
            <Link to="/scans/sample/report" className="font-semibold text-indigo-deep underline decoration-indigo/30 underline-offset-4 hover:decoration-indigo">
              See the whole sample report
            </Link>
          </div>
          <div className="rounded-xl border border-rule px-5 sm:px-7">
            <FindingEntry finding={sample} open drawMarks />
          </div>
        </div>
      </section>

      <section aria-labelledby="how-heading" className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
        <h2 id="how-heading" className="text-[1.7rem] font-bold tracking-[-0.02em]">How a scan works</h2>
        <ol className="mt-8 grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step, i) => (
            <li key={step.title}>
              <span className="text-[2rem] leading-none font-bold text-indigo/25" aria-hidden="true">{i + 1}</span>
              <h3 className="mt-2 text-[1.08rem] font-semibold">{step.title}</h3>
              <p className="mt-1.5 text-[0.95rem] leading-relaxed text-ink-soft">{step.body}</p>
            </li>
          ))}
        </ol>

        <div className="mt-14 max-w-3xl border-l-2 border-ink/70 pl-5">
          <h2 className="text-[1.08rem] font-semibold">What a scan cannot see</h2>
          <p className="mt-1.5 text-[0.98rem] leading-relaxed text-ink-soft">
            Pages behind a login, how data is stored or shared behind the scenes, and anything a visitor cannot observe.
            Results are potential issues to review, not a legal finding.
          </p>
        </div>
      </section>
    </>
  );
}
