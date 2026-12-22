import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import clsx from "clsx";
import { Check } from "lucide-react";
import { startScan } from "../lib/api";
import { COMING_SOON, LAW_NAME } from "../lib/laws";
import { SAMPLE_SCAN } from "../lib/sample";
import { normaliseUrl } from "../lib/url";
import { usePageTitle } from "../lib/usePageTitle";
import DutiesStart from "../components/DutiesStart";
import FindingEntry from "../components/FindingEntry";
import TypedPlaceholder from "../components/TypedPlaceholder";

const EXAMPLE_URL = "yourshop.in";

const STEPS = [
  { title: "Collect evidence", body: "A crawler opens the home page, then privacy, legal, form and footer links, up to 10 pages. It never fills in or submits a form. It reads each page the way a visitor's browser shows it." },
  { title: "Find the clauses", body: "Each check is tied to fixed clauses of the DPDP Act and Rules, quoted from the official gazette text." },
  { title: "Run the checks", body: "Fixed rules look for a reachable privacy notice and for consent boxes that are already ticked. A language model running on our own computer reads the notice, and must quote it word for word. If the evidence is not clear enough to decide, the check is marked for human review." },
  { title: "Write the report", body: "Each potential issue comes with its evidence, the clause it relates to and a suggested fix. Anything without a clause to cite is left out." },
];

export default function NewScan() {
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string>();
  const [starting, setStarting] = useState(false);
  const isOpen = useRef(false);
  usePageTitle("New scan");

  useEffect(() => {
    isOpen.current = true;
    return () => {
      isOpen.current = false;
    };
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const normalised = normaliseUrl(url);
    if (!normalised) {
      setError(`Enter a full web address, like ${EXAMPLE_URL}`);
      return;
    }
    setError(undefined);
    setStarting(true);
    try {
      const id = await startScan(normalised);
      // Someone who has moved to another page stays there. The scan is in their list.
      if (isOpen.current) navigate(`/scans/${id}`);
    } catch (e) {
      setError((e as Error).message);
      setStarting(false);
    }
  }

  return (
    <>
      <section className="mx-auto max-w-6xl px-5 pt-14 pb-16 sm:px-8 sm:pt-20">
        <form onSubmit={submit} noValidate>
          <h1 className="sr-only">Start a compliance scan</h1>
          <div className="max-w-5xl text-[clamp(2rem,5.2vw,3.6rem)] leading-[1.18] font-bold tracking-[-0.03em]">
            <label htmlFor="url" className="mr-[0.3em]">Check</label>
            <span className="relative inline-block w-full max-w-[13em] align-baseline">
              <input
                id="url"
                type="text"
                inputMode="url"
                autoComplete="url"
                spellCheck={false}
                placeholder={EXAMPLE_URL}
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value);
                  setError(undefined);
                }}
                aria-invalid={!!error}
                aria-describedby={error ? "url-error" : undefined}
                className={clsx(
                  "peer w-full border-b-[3px] bg-transparent pb-0.5 font-bold text-indigo placeholder:text-transparent focus:placeholder:text-ink/25 focus:outline-none",
                  error ? "border-high" : "border-ink/80 focus:border-indigo",
                )}
              />
              {!url && <TypedPlaceholder text={EXAMPLE_URL} />}
            </span>{" "}
            <span id="laws-label">against</span>
          </div>
          {error && (
            <p id="url-error" role="alert" className="mt-3 text-[0.98rem] font-medium text-high">
              {error}
            </p>
          )}

          <div className="mt-5 max-w-5xl">
            <ul aria-labelledby="laws-label" className="flex flex-wrap gap-2.5 text-[clamp(1.02rem,1.6vw,1.3rem)] font-semibold tracking-[-0.01em]">
              <li className="flex items-center gap-2.5 rounded-full border-2 border-indigo bg-indigo py-2.5 pr-5 pl-3.5 text-surface">
                <span aria-hidden="true" className="grid size-5 place-items-center rounded-full bg-mark text-indigo-deep">
                  <Check className="size-3" strokeWidth={3.5} />
                </span>
                DPDP Act 2023 and Rules 2025
              </li>
              {COMING_SOON.map((id) => (
                <li key={id} className="flex items-baseline gap-2 rounded-full border-2 border-dashed border-ink/20 px-5 py-2.5 text-ink-soft">
                  {LAW_NAME[id]} <span className="text-[0.8rem] font-medium tracking-normal">coming soon</span>
                </li>
              ))}
            </ul>
            <p className="mt-6 mb-5 max-w-[60ch] text-[1.12rem] leading-relaxed text-ink">
              You get a list of potential data protection issues, each with the evidence found and the clause it
              relates to.
            </p>
            <DutiesStart />
          </div>

          <div className="mt-9 flex flex-wrap items-center gap-x-6 gap-y-3">
            <button
              type="submit"
              disabled={starting}
              className="rounded-lg bg-ink px-6 py-3.5 text-[1.05rem] font-semibold text-surface transition-colors hover:bg-indigo-deep disabled:opacity-60"
            >
              {starting ? "Starting…" : "Start scan"}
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
                Here is one from a sample report for a fictional craft shop. The marked words come from its privacy
                notice; the margin quotes the law.
              </p>
            </div>
            <Link to="/scans/sample/report" className="font-semibold text-indigo-deep underline decoration-indigo/30 underline-offset-4 hover:decoration-indigo">
              See the whole sample report
            </Link>
          </div>
          <div className="rounded-xl border border-rule px-5 sm:px-7">
            <FindingEntry finding={SAMPLE_SCAN.findings[0]} open drawMarks />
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
