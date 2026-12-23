# DPDP website scan (v1)

Status: ready-for-agent

Based on the project brief and the design decisions of 2026-12-22 (D1–D15). Points marked **(new)** were settled while writing this spec and aren't in the decisions document yet. Add them there before building on them.

## Problem Statement

Small businesses, students and startups in India publish websites that collect personal data without knowing what the Digital Personal Data Protection (DPDP) Act 2023 and DPDP Rules 2025 expect of them. Existing scanners mostly report whether something exists, such as a privacy policy link. They don't read the policy and say whether it covers what the law asks for, or point to the clause behind each result.

The project has a polished interface, but every scan in it is simulated. A user who enters a real address gets canned findings about a fictional shop.

## Solution

A user enters a website address and starts a scan against the DPDP Act and Rules. The system crawls a few public pages, runs six checks and shows progress live. The report lists potential issues, each with the evidence found, the exact clause it relates to and a suggested fix.

Checks that passed are listed too. Checks the system couldn't decide appear separately as "needs human review" and never count as issues. The report says which version of the law it used and whether the cited clauses are in force yet.

## User Stories

### Starting a scan

1. As a site owner, I want to enter my website address and start a scan, so that I can learn about potential issues without hiring someone first.
2. As a site owner, I want to type an address without `https://`, so that I don't have to think about URL format.
3. As a site owner, I want a clear message when my address is invalid, so that I can correct it.
4. As a site owner, I want the DPDP Act and Rules offered as one choice, so that I don't have to know how they fit together.
5. As a site owner, I want other laws shown as "coming soon" and not selectable, so that I'm not misled about what was checked.
6. As a site owner, I want the scan to start straight away and give me a page I can return to, so that I don't have to wait on a loading form.

### Following progress

7. As a site owner, I want to see which stage the scan is in, so that I know it is working.
8. As a site owner, I want to see pages as they are visited, so that I know what is being examined.
9. As a site owner, I want to reload the progress page without losing the scan, so that a browser hiccup doesn't cost me the result.
10. As a site owner, I want to be told when a scan has failed, so that I don't wait forever.
11. As a site owner, I want areas that v1 doesn't check shown as skipped, so that I don't read silence as a pass.

### Reading the report

12. As a site owner, I want to know whether visitors can reach a privacy notice from my home page, so that I can add a missing link.
13. As a site owner, I want to know whether my notice lists the personal data I collect and why, so that I can fill the gaps.
14. As a site owner, I want to know whether my notice explains how to withdraw consent and exercise rights, so that visitors can act on them.
15. As a site owner, I want to know whether my notice explains how to complain to the Data Protection Board, so that I can add the missing wording.
16. As a site owner, I want to know whether I publish a contact for data questions, so that visitors know whom to ask.
17. As a site owner, I want to know whether my forms use pre-ticked or bundled consent, so that I can fix them.
18. As a site owner, I want each issue explained in plain language with a suggested fix, so that I can act without legal training.
19. As a site owner, I want each issue to show the page and the words or element behind it, so that I can verify it myself.
20. As a site owner, I want to be told what was searched when something is missing, so that I can judge whether the scan looked in the right place.
21. As a compliance reviewer, I want every issue to cite an exact clause with its stored text, so that I can check the reasoning.
22. As a compliance reviewer, I want to see whether a fixed rule or the language model made the finding, so that I know how much scrutiny it needs.
23. As a compliance reviewer, I want undecided checks listed under "needs human review" with a reason, so that I know what is left for me.
24. As a compliance reviewer, I want the version date of each law shown, so that I know which text was used.
25. As a compliance reviewer, I want to know when the cited clauses come into force, so that I don't treat an upcoming duty as a current one.
26. As a site owner, I want to see the checks that passed, so that I know what already works.
27. As a site owner, I want findings worded as potential issues, so that I don't mistake the report for legal advice.
28. As a site owner, I want to print the report or download it as JSON, including undecided checks, so that I can share the full result.
29. As a first-time visitor, I want a sample report that matches what v1 checks, so that I know what to expect.
30. As a returning user, I want a list of scans I started in this browser, so that I can reopen a report.
31. As a returning user, I want to remove a scan from that list, so that it stays tidy.
32. As a reader, I want to browse the stored law text, so that I can read a clause in context.

### Sites that are hard to scan

33. As the owner of a site with a non-English policy, I want the language-model checks marked "not assessed (language)" while the other checks still run, so that I get an honest partial result.
34. As the owner of a site that blocks crawlers, I want affected checks marked as blocked by robots.txt, so that my choice is respected and explained.
35. As the owner of a site that is down, I want checks marked unreachable, so that an outage isn't reported as a violation.
36. As the owner of a site built with JavaScript, I want pages rendered before they are read, so that my content isn't reported missing.
37. As a site owner, I want results from the fixed rules even if the language model is unavailable, so that the scan is still useful.

### Being crawled

38. As a website operator, I want the crawler to identify itself, obey robots.txt, limit its pages and pause between requests, so that it doesn't burden my site.
39. As a website operator, I want the crawler to only look at forms and never submit them, so that it doesn't create junk records.

### Building and running it

40. As the developer, I want frontend types generated from the backend contract, so that the two can't drift apart.
41. As the developer, I want one command to start the whole system, so that I can demo it on another machine.
42. As the developer, I want scans interrupted by a restart marked failed, so that none stays "running" forever.
43. As the developer, I want to swap the language model without touching the checks, so that I can compare models and add hosted ones later.
44. As the developer, I want precision and recall measured on labelled real sites, so that my accuracy claims are honest.
45. As the developer, I want evaluation sites saved as snapshots, so that results can be reproduced after the live sites change.

## Implementation Decisions

### Checks

| # | Check | Method | Clause (provisional) | Severity (new) |
|---|---|---|---|---|
| C1 | A privacy notice can be reached from the home page | rule | s. 5 | high |
| C2 | The notice lists the personal data collected and the purpose | LLM | s. 5(1)(i), r. 3 | high |
| C3 | The notice explains how to withdraw consent and exercise rights | LLM | s. 5(1)(ii), s. 6(4), ss. 11–13 | high |
| C4 | The notice explains how to complain to the Data Protection Board | LLM | s. 5(1)(iii) | medium |
| C5 | Contact details are published for a DPO or a person who can answer questions | rule, then LLM | s. 8(9) | medium |
| C6 | Forms collecting personal data have no pre-ticked or bundled consent | rule | s. 6(1) | high |

- Each check owns a fixed list of clause IDs and a fixed severity. Retrieval never chooses a citation.
- Clause numbers must be confirmed against the gazette text during ingestion, before any check ships.
- Every check ends in exactly one place: findings, passed or not assessed.

### Outcomes

- **Verdicts (new):** `present` becomes a pass. `absent` and `partial` become findings, and the explanation says which. For a check asked in parts, a missing part is what makes it partial, and `partial` for a single part goes to review (D20). `unclear` becomes not assessed.
- **Quote check:** a non-empty quote must appear word for word in the crawled text, otherwise the verdict becomes `unclear`. `present` and `partial` require a quote; `absent` may have none and is reported with absence evidence **(new)**.
- **No notice found (new):** C1 becomes a finding. C2–C4 are not assessed with reason `unreachable`, so that one missing page doesn't produce four findings.
- **No personal-data form found (new):** C6 passes, and its title says that no such form was found on the pages visited.
- **Site unreachable (new):** the scan completes with all six checks not assessed. `failed` is kept for faults in our own system.
- **Model unavailable or returning invalid output (new):** checks that need it are not assessed, with the reason `model` (D22), the privacy agent is marked failed with a note, and rule results are still reported.
- For C5, the finding's method is whichever step decided it **(new)**.

### Modules

- **Contract:** Pydantic models are the source of truth and already exist. The frontend's types are still written by hand and lack the not-assessed list, so the generation command must be added and the hand-written types replaced.
- **Law store:** ingests the gazette PDFs, splits them by section and stores each clause with its law, reference and version. Checks look clauses up by ID.
- **Crawler:** takes an address and returns an evidence bundle of pages, text, links, forms, cookies and requests. It uses Playwright with JavaScript rendering, visits at most 10 pages, finds pages through footer links, obeys robots.txt, waits at least 1 second between requests and identifies itself as `AnupalanBot/0.1`. It never submits forms. Cookies and requests are recorded but not checked.
- **Policy retrieval:** chunks and embeds the crawled policy with local `multilingual-e5-small` in pgvector, and returns the top chunks for a check.
- **Judge:** a `judge()` interface that takes the check's question, the exact clause text and policy chunks. The first backend is Ollama with JSON-schema output: `qwen3:4b` for development, `qwen3:8b` as the candidate. Its result has this shape:

  ```
  {verdict: present | absent | partial | unclear, quote, reason}
  ```

- **Checks:** take evidence and return an outcome. Rules run first, and the model is used only where text needs interpreting.
- **Pipeline:** plain asyncio: crawl, classify, run checkers in parallel, report. Routing is a pure function. No LangGraph, Celery or Redis.
- **Evaluation:** scores saved snapshots of labelled sites and reports precision and recall per check and overall.

Policy text is untrusted input. The judge treats it as data to assess, has no tools, and can only return the shape above **(new)**.

### API

All routes sit under `/api`, matching the frontend's development proxy.

| Route | Behaviour |
|---|---|
| `POST /api/scans` | Validates the address and laws, starts a background task and returns the scan ID at once |
| `GET /api/scans/{id}` | Returns the current `Scan`, or 404 |
| `GET /api/scans/{id}/events` | Server-Sent Events. Sends the full current `Scan` on connect and after each change, and closes when the scan ends **(new)** |
| `GET /api/laws` | Returns the stored laws and clauses **(new)** |

- Empty optional fields are left out of responses, as the generated types expect.
- Laws that v1 doesn't support are rejected with a validation error **(new)**.
- Addresses that resolve to private, loopback or link-local networks are rejected, including after redirects. A setting allows local fixture sites in tests **(new)**.
- On startup, any scan still marked running is marked failed.

### Frontend

- The simulated scan module is replaced by API calls. Its read functions are synchronous today, so they and the scan hook become asynchronous, with loading and error states.
- The progress page gains a failed state, and its limit text changes from 25 pages to 10.
- The report and JSON export gain the "needs human review" list.
- The scan form offers DPDP as one choice and shows the other laws as "coming soon". Copy that promises cookie, accessibility or e-commerce checks is corrected.
- The law library reads from the API. The clause texts in the frontend are sample excerpts, so they must not appear next to real findings.
- The sample report is cut down to DPDP findings from C1–C6 **(new)**.
- The scan list keeps scan IDs in the browser. Removing one removes it from that list only. There is no endpoint listing everyone's scans, because v1 has no accounts **(new)**.

### Law version and commencement (new)

- Each law's version note states when the cited provisions come into force. The report and library show it, and wording changes with it: before that date, findings describe a gap against an upcoming requirement.
- No contract change is needed, because the version note field already exists.

### Packaging

- Python 3.12 managed with uv, and a root Docker Compose file running Postgres with pgvector, Ollama, the API and the frontend.

## Testing Decisions

**One seam: the HTTP API.** A test serves a fixture website locally, starts a scan with `POST /api/scans`, follows it to the end and asserts on the returned `Scan`. The crawler, retrieval, checks and Postgres are real. Only `judge()` is replaced, by a scripted fake. The delay between requests can be configured so tests run quickly.

A good test asserts what an API user can see: which checks landed in findings, passed or not assessed, with which clauses, evidence and reason. It doesn't assert on internal calls, prompts, chunk boundaries or log wording. It should survive a rewrite of the pipeline.

Three or four fixture sites cover the cases below, with small variations where needed:

- **Compliant site:** no findings, all six checks passed.
- **Poor site:** the expected finding for each check, each with a clause that `GET /api/laws` returns.
- **No notice:** one C1 finding, with C2–C4 not assessed.
- **Non-English policy:** language-model checks not assessed for language, rule checks still decided.
- **Blocked by robots.txt or unreachable:** the matching reason, and no findings.
- **JavaScript-rendered notice:** found and read.

Further cases at the same seam:

- An invented quote from the fake judge becomes not assessed.
- A failing judge still leaves the rule results in the report.
- A restart during a scan leaves it failed.
- The crawler stays within 10 pages, sends its own user agent and never submits a form, as seen in the fixture site's request log.
- Private addresses and unsupported laws are rejected.

**Evaluation is separate from the tests.** It runs the real model on snapshots of about 20 hand-labelled Indian sites. The target is precision of at least 0.9 on reported findings; recall may be lower. It decides which model is used and doesn't run with pytest.

**Frontend:** covered by type checking against the generated types and a manual pass through a real scan. No frontend test seam is added.

**Prior art:** none. The repo has no tests yet. Pytest is already a development dependency.

## Out of Scope

- GDPR, ePrivacy, WCAG and e-commerce rules
- Reporting on trackers or cookies
- Children's data (s. 9) and retention (s. 8(7)), which can't be verified from outside a site
- Language-model judgment of non-English policies
- Hosted language-model APIs
- Accounts, scans saved across devices, scheduled re-scans, and PDF or CSV export
- Pages behind a login, internal systems and legal determinations
- Retrieval over the law text to choose citations
- LangGraph, Celery and Redis

## Further Notes

- **The checked duties don't appear to be in force yet.** Secondary sources say sections 5, 6 and 8 and Rule 3 start 18 months after the Rules were notified in November 2025, around 13 May 2027 (some say 12 May). In January 2026 the ministry proposed a shorter deadline for Significant Data Fiduciaries; I couldn't confirm the outcome. Check the gazette during ingestion.
- **C3's citation may be too broad.** From memory, s. 5(1)(ii) refers to rights under s. 6(4) and s. 13 only, while Rule 3 speaks of rights more generally. Settle this against the gazette before C3 reports a missing right under ss. 11–12.
- **Section 5 notices accompany requests for consent.** A site relying on another ground may not need one, and the scanner can't see which ground applies. This is another reason to say "potential issue".
- **Top-chunk retrieval can cause false "absent" verdicts** when the relevant passage isn't retrieved. The evaluation should separate retrieval misses from judge mistakes.
- **Build order:** contract and generated types; law ingestion and citation check; fixture sites, crawler and rule checks; retrieval, judge and C2–C4; API, progress and frontend; evaluation and model choice. Because tests go through the API, a minimal version of the scan routes is needed by the third step, earlier than the decisions document places it.

Sources for commencement: [PIB document, November 2025](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf), [Taxmann analysis](https://www.taxmann.com/post/blog/analysis-indias-dpdp-act-and-rules/), [S.S. Rana on the proposed shorter timeline](https://ssrana.in/articles/meity-plans-to-cut-short-dpdp-compliance-timeline-and-notify-cross-border-restrictions-for-sdfs/). These were read as search summaries, not in full.
