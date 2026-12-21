# Website Compliance Checker (working title: Anupalan)
 
An agentic AI system that scans a website and reports potential violations of government and international rules (data protection, cookies, accessibility, e-commerce), with every finding tied to the exact clause it relates to.
 
> **Disclaimer:** This tool reports *potential* issues from externally observable evidence. It is not legal advice and does not replace a qualified compliance professional.
 
---
 
## 1. Description
 
Small businesses, students and startups often publish websites without knowing which laws apply or whether they comply. Existing scanners mostly check whether things exist (a cookie banner, a privacy policy link, HTTPS). They rarely read a policy and judge whether it covers what the law requires.
 
This project combines:
 
- **A crawler** that collects evidence from a live website (pages, text, cookies, scripts, forms).
- **RAG (Retrieval-Augmented Generation)** over legal texts, so judgments are grounded in real clauses.
- **Specialised agents** that each check one area of compliance.
- **An orchestrator** that decides which agents apply, runs them, and merges results.
- **A report generator** that outputs findings with severity, evidence, clause citation and a suggested fix.
 
## 2. Goals
 
- Let a user enter a URL and choose which rules to check against.
- Produce an explainable report: *what is wrong, where, which clause, how to fix it.*
- Never report a violation without a retrieved clause to cite.
- Keep deterministic checks rule-based; use the LLM only where judgment is needed.
 
## 3. Scope (v1)
 
Start small and reliable: **one law and 5 to 6 solid checks.**
 
| Area | Example regulations | Example checks |
|---|---|---|
| Data protection (India) | DPDP Act 2023, DPDP Rules 2025 | Privacy notice present, purpose stated, consent mechanism, user-rights and grievance contact |
| Data protection (international) | GDPR | Articles 13/14 notice content, lawful basis mentioned |
| Cookies and tracking | ePrivacy, GDPR | Banner present, trackers firing before consent |
| Accessibility | WCAG 2.2 | Alt text, contrast, labels (via axe-core) |
| E-commerce | Consumer protection / e-commerce rules | Seller details, refund policy, grievance officer |
 
Out of scope for v1: internal systems, backend data handling, legal determinations, authenticated areas of a site.
 
## 4. Architecture
 
```
User (URL + rule set)
        |
   Orchestrator  ---> decides which agents apply
        |
  +-----+---------+------------------+------------------+
  |               |                  |                  |
Crawler      Privacy agent     Cookie/consent      Accessibility
agent        (RAG on law)      agent               agent (axe-core)
  |               |                  |                  |
  +-------> evidence store (Postgres) <------------------+
                  |
          Rules knowledge base (pgvector)
                  |
            Report agent --> report (findings + citations)
```
 
### Components
 
- **Crawler agent:** Playwright; visits home, privacy policy, terms, contact, checkout; captures text, cookies, network requests, forms. Respects robots.txt and rate limits.
- **Rules knowledge base (RAG):** legal texts split by clause or article; embeddings stored in pgvector with metadata (law, section, jurisdiction, version).
- **Checker agents:** one per area. Deterministic checks first; LLM judgment only for text interpretation (e.g. "does this policy state retention periods?").
- **Orchestrator:** picks applicable agents based on site type and user selection (e.g. shop gets the e-commerce agent), runs them, handles failures.
- **Report agent:** merges findings, assigns severity, attaches evidence and clause citations, suggests remediation.
 
## 5. Accuracy and safety principles
 
1. **Citation required:** no retrieved clause, no reported violation.
2. **Hybrid checks:** rule-based where possible, LLM where necessary.
3. **Wording:** findings are "potential issues", never legal conclusions.
4. **Evaluation set:** a hand-checked set of sites to measure precision and recall.
5. **Versioned laws:** store the law version/date with each chunk so reports state which text they used.
6. **Ethical crawling:** honour robots.txt, identify the crawler, throttle requests.
 
## 6. Tech stack
 
- **Backend:** Python, FastAPI, Pydantic
- **Database:** PostgreSQL with pgvector (evidence + embeddings)
- **Agents / orchestration:** LangGraph (or a simple custom orchestrator first)
- **Crawling:** Playwright, axe-core for accessibility
- **LLM + embeddings:** any provider via an abstraction layer
- **Frontend:** React + TypeScript (results dashboard)
- **Infra:** Docker, deployed on Render / Railway / AWS
- **Testing:** pytest; evaluation scripts for RAG and findings
 
## 7. Roadmap
 
1. **Foundation:** pick one regulation, ingest and chunk its text, build retrieval, test retrieval quality.
2. **Crawler:** collect policy pages, cookies and network calls from a few test sites.
3. **First checker:** privacy-notice agent with cited findings.
4. **Report:** structured JSON report, then a simple UI.
5. **More checkers:** cookies/consent, accessibility, e-commerce.
6. **Orchestrator:** routing, parallel runs, retries.
7. **Evaluation:** benchmark against hand-labelled sites; tune retrieval and prompts.
8. **Polish:** auth, saved scans, scheduled re-scans, export (PDF/CSV).
 
## 8. Reference tools to study
 
- DPDPA Readiness Scanner (India-specific, maps findings to provisions)
- Blacklight by The Markup (open-source tracker detection)
- Website Evidence Collector by the EDPS (regulator-built evidence collection)
- GDPR Analyzer (small open-source GDPR checker)
- CookieYes, iubenda and PrivacyChecker scanners (for the checks they run)
 
## 9. Differentiator
 
Most scanners check *presence*. This project adds **text-level judgment grounded in the law**: it reads the policy, retrieves the relevant clauses, explains the gap in plain language, and cites the clause.
 
## 10. Open questions
 
- Which regulation to implement first (DPDP Act vs WCAG)?
- Which LLM and embedding provider to use?
- How to handle multi-language privacy policies (Hindi, regional languages)?
- How often should legal texts be refreshed?
 