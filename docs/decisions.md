# Design decisions (v1)

Settled in a design review on 2026-12-22. `info.md` describes the idea. This file records what v1 actually builds. Change a decision here before changing the code that depends on it.

## Purpose and scope

| # | Decision |
|---|---|
| D1 | A personal project. Build for a strong demo and an honest evaluation. Auth, saved scans, scheduled re-scans and export wait until there is a real user. |
| D2 | v1 checks one law: the DPDP Act 2023 together with the DPDP Rules 2025. GDPR, ePrivacy, WCAG and e-commerce come in later versions and stay "coming soon" in the UI. |
| D3 | The tracker check is off in v1, because DPDP has no cookie rule and the only available citation (s. 6) is weak. The crawler still records cookies and requests. |
| D4 | English-only LLM judgment. A non-English policy gets "not assessed (language)" for the LLM checks, and the rule checks still run. |

## v1 checks

Citations were confirmed on 2026-12-22 against the gazette text of the Act and the Rules. They cite whole sub-sections and sub-rules, which is how the law store keeps them; the item in brackets is the part that applies.

| # | Check | Method | Clause |
|---|---|---|---|
| C1 | A privacy notice can be reached from the home page | rule | s. 5(1) |
| C2 | The notice lists the personal data collected and the purpose | LLM | s. 5(1)[(i)], r. 3[(b)] |
| C3 | The notice explains how to withdraw consent and exercise rights | LLM | s. 5(1)[(ii)], s. 6(4), r. 3[(c)], r. 14(1) |
| C4 | The notice explains how to complain to the Data Protection Board | rule, then LLM | s. 5(1)[(iii)], r. 3[(c)(iii)] |
| C5 | Contact details are published for a DPO or a person who can answer questions | rule, then LLM | s. 8(9), r. 9 |
| C6 | Forms collecting personal data have no pre-ticked or bundled consent | rule | s. 6(1) |

**C3's scope.** Section 5(1)(ii) covers only the rights in s. 6(4) (withdrawal) and s. 13 (grievance redressal). The duty to explain how to exercise the other rights comes from r. 3(c)(ii) ("her rights under the Act") and r. 14(1), which has the means of making a request published on the website or app. So C3 cites those rules, not ss. 11–12, which create the rights but don't require a notice to describe them.

**Commencement.** The duties behind C1–C6 are not in force yet. G.S.R. 843(E) (for the Act) and r. 1(4) (for the Rules) start them eighteen months after the Gazette of 13 November 2025, which gives 13 May 2027. The notification's PDF was digitally signed on 14 November 2025, so the date could be argued to be a day later. A shorter period for Significant Data Fiduciaries was proposed in January 2026; no notification of it was found.

**Law text.** The version date is stored once per law and applies to all its clauses. Loading a new text replaces the old one, so keeping older versions for past reports is left for later. The stored Rules include the corrections in G.S.R. 892(E) of December 2025. Schedules are not stored. The Removal of Difficulties Order of October 2026, reported to correct ss. 9 and 10, is not applied: no check uses those sections and the official text wasn't checked.

Children's data (s. 9) and retention (s. 8(7)) are out of scope because they can't be verified from outside the site.

## Accuracy

| # | Decision |
|---|---|
| D5 | Each check has a curated, fixed list of clause IDs and a fixed severity. Runtime retrieval never chooses a citation. |
| D6 | RAG works on the policy text. The crawled policy is chunked and embedded, and the top chunks for each check go to the judge together with the exact clause text. Law chunks are stored with version metadata but looked up by ID in v1. |
| D7 | Each LLM verdict has the shape `{verdict: present \| absent \| partial \| unclear, quote, reason}`. If `quote` doesn't appear word for word in the crawled text, the verdict becomes `unclear`. |
| D8 | `unclear`, language, robots and unreachable outcomes go to `notAssessed` ("needs human review"), never to `findings`. |
| D9 | Evaluation uses 3–4 fixture sites for pytest and about 20 hand-labelled real Indian sites with saved snapshots. Target precision on reported findings is at least 0.9. Recall may be lower. |

## System

| # | Decision |
|---|---|
| D10 | Pydantic models in `backend/src/anupalan/contract.py` are the API contract. `frontend/src/lib/types.ts` is generated from them (`npm run gen:types`) and never edited by hand. |
| D11 | Orchestration is a plain asyncio pipeline (crawl → classify → checkers in parallel → report) with a pure-function router. LangGraph only when a real loop exists. |
| D12 | `POST /scans` returns an ID straight away. The scan runs as a background asyncio task that writes status to Postgres, and the UI follows progress over SSE. No Celery or Redis. A scan interrupted by a restart is marked `failed`. |
| D13 | The LLM runs locally through Ollama (`qwen3:4b` for development, `qwen3:8b` as the candidate) behind a `judge()` interface, with Ollama's JSON-schema output. Hosted LLM APIs come in later versions as another backend of the same interface. Embeddings use local `multilingual-e5-small`. |
| D14 | The crawler uses Playwright with JavaScript rendering, at most 10 pages per scan, and visits privacy links first, then pages that lead to policies, then likely form pages, then the footer. It leaves the site only for a privacy link that may be the site's own notice. It obeys robots.txt, waits at least 1 second between requests, and identifies itself as `AnupalanBot/0.1`. If robots.txt can't be fetched because of a server error, the site isn't crawled. A longer Crawl-delay is followed, up to 10 seconds. |
| D15 | Repo layout: `backend/` (uv, Python 3.12), `frontend/`, and a `docker-compose.yml` at the root with Postgres+pgvector, Ollama, the API and the frontend. |
| D16 | The browser's traffic goes through a filtering proxy inside the backend, which refuses private networks. This covers redirects and everything a page loads. |
| D17 | At most two scans run at once. Others wait. |
| D18 | C1 reports a missing notice only when the home page clearly loaded and the search was complete. Anything less certain is not assessed. Footer pages over the page limit don't count against that; the evidence lists the pages that were read. |
| D19 | C6 reports a problem only when the wording is an exact match for a request: consent to marketing or to the use of personal data that is ticked before the visitor acts, or one agreement that covers both the terms and marketing. Related but inexact wording goes to review, and so do a pre-ticked agreement to terms alone, a single agreement to terms and privacy policy, hidden forms, ticked boxes without a label, lists, boxes outside the form, and form pages that couldn't be read. Text not in English gets the reason `language`. Cookie settings are ignored. The crawler visits up to 3 likely form pages (sign-up, contact, checkout) before other footer pages, and skips addresses that may change something. It stops pages from submitting forms by themselves. Embedded frames aren't read; a known form service goes to review. |
| D20 | The judge gets one simple question at a time, because `qwen3:4b` misjudged compound ones, and gives its reason before its verdict. On ten short made-up notices an early version got 19 of the 19 parts with a clear answer right (the vaguest notice left one part open); asking for the quote first made it answer `absent` to everything. C2 asks two: does the notice name at least one specific kind of data, and at least one specific use. Whether the list is complete can't be seen from outside. All parts present passes, a missing part is a finding that names it, and anything else goes to review, including `partial` for a single part. The judge reads 4 passages, then 10 and 10 more if it needs them. A short notice is read whole; for a longer one, the passages closest to the topic come first. A part counts as missing only when the whole notice was read: every passage, every linked privacy or policy page, no collapsed section about personal data, and all of it in English (judged by common English words, with one sentence in an Indian script or in romanised Hindi enough to stop a finding; a menu of languages is ignored). An invented quote makes any answer `unclear`. So does any quote with `absent`, because the model once quoted the very sentence it said was missing. So does a quote whose sentence starts with a denial. A pass shows its quotes, because a real quote can still be beside the point. Quotes must have at least 3 words, and only their punctuation may be straightened. Reports use fixed wording, never the model's own. Rule checks run before the model's, which share one processor and so run one after another (D11). |
| D21 | A rule settles what wording alone can, and the judge gets the rest. For C3 and C4, a long notice is read only where it mentions the subject, if it does anywhere; a short one is always read whole (D20). **C3:** the judge is asked how to withdraw consent, and how to see, correct or erase data. When the notice mentions either (by a list of common words), the judge isn't believed if it says the notice is silent. C3 doesn't yet ask about grievance redressal by the site itself (s. 13), which s. 5(1)(ii) also requires. **C4:** a notice that never names the Board is a rule finding, unless it describes complaints to a regulator that may be the Board under another name. A quote must name the Board. Saying that people can complain to it is enough, because asking for the exact steps would send nearly every notice to review. **C5:** a data protection officer followed by an email address or phone number, or a mailbox named for privacy, passes on any page of the site; a grievance officer passes only in the notice, because other laws ask for one too. A rule never decides that a contact is missing. If a page outside the notice may have one, that goes to review. Without a notice, C5 can pass but is never a finding, so that one missing page doesn't become two. |
| D22 | When the language model fails, the checks that needed it go to review with their own reason, `model`, and the privacy agent is marked failed. The spec had `unclear`, but that would look the same as an unclear notice in the report and its JSON. Each check still tries, except after two timeouts of 4 minutes: one may only mean that the computer went to sleep, but more would hold up the scan. |
| D23 | `docker compose up -d --wait` starts everything, and only the site and the database are open, to this computer alone. The crawler's browser runs without its own sandbox, as Playwright starts it by default, but not as root. Its traffic can't reach private addresses (D16), though a break-out from the browser could reach the database and Ollama. Before hosting this for others, move the browser into a container of its own. |

## Build order

1. Contract: Pydantic models, TypeScript generation, and the frontend on generated types.
2. Ingest the DPDP Act and Rules (gazette PDFs, chunked by section, versioned), and verify C1–C6 citations.
3. Fixture sites, the crawler, and rule checks C1, C5 and C6 under pytest.
4. Policy chunking and retrieval, `judge()` on Ollama, the quote check, and C2–C4.
5. API, background jobs and SSE, then connect the frontend.
6. Evaluate on the real sites and choose the model.
