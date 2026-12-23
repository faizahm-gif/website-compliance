"""The v1 checks. Each has a fixed severity and a fixed list of clauses to cite.

Rules decide from the crawl alone. Questions go to the judge, which reads the privacy notice. Some checks try a rule first.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

from anupalan.contact import find_data_contact, may_have_contact_elsewhere
from anupalan.contract import (
    AbsenceEvidence,
    Area,
    CheckMethod,
    ElementEvidence,
    Evidence,
    Finding,
    NotAssessedCheck,
    NotAssessedReason,
    PassedCheck,
    Severity,
)
from anupalan.crawler import Crawl, Purpose, Visit
from anupalan.forms import Choice, Doubt, Problem
from anupalan.judge import Verdict
from anupalan.notice import is_placeholder, is_vendor, may_mention_personal_data, names_site, same_site
from anupalan.policy import Policy, Question
from anupalan.wording import is_latin, pattern

Outcome = Finding | PassedCheck | NotAssessedCheck


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    """What is true of a site that passes."""
    severity: Severity
    clause_ids: list[str]
    run: Callable[["Check", Crawl, Policy], Awaitable[Outcome]]
    area: Area = Area.privacy

    def passed(self, title: str | None = None, evidence: list[Evidence] | None = None) -> PassedCheck:
        return PassedCheck(
            id=self.id, area=self.area, title=title or self.title, clause_ids=self.clause_ids, evidence=evidence or []
        )

    def not_assessed(self, reason: NotAssessedReason) -> NotAssessedCheck:
        return NotAssessedCheck(
            id=self.id, area=self.area, title=self.title, clause_ids=self.clause_ids, reason=reason
        )

    def finding(self, *, title: str, explanation: str, evidence: list[Evidence], fix: str, method: CheckMethod) -> Finding:
        return Finding(
            id=self.id,
            area=self.area,
            severity=self.severity,
            title=title,
            explanation=explanation,
            evidence=evidence,
            clause_ids=self.clause_ids,
            fix=fix,
            method=method,
        )


def _why_unread(visits: list[Visit]) -> NotAssessedReason:
    return NotAssessedReason.robots if any(v.disallowed for v in visits) else NotAssessedReason.unreachable


def _why_home_is_unread(home: Visit) -> NotAssessedReason | None:
    """Without a home page that clearly loaded, no check can say anything about the site."""
    if not home.opened:
        return _why_unread([home])
    if not home.text.strip() or is_placeholder(home.text):
        return NotAssessedReason.unclear
    return None


def _is_own_notice(visit: Visit, crawl: Crawl) -> bool:
    return (
        visit.opened
        and visit.final_url != crawl.home.final_url
        and not is_vendor(urlsplit(visit.url).netloc, crawl.home.host)
        and visit.reads_as_notice
        and (same_site(visit.host, crawl.home.host) or names_site(visit.text, crawl.home.host))
    )


def own_notices(crawl: Crawl) -> list[Visit]:
    """The site's privacy notices: pages that a link called a notice, and that read like one."""
    linked = {
        link.url
        for page in crawl.pages
        for link in page.links
        # A page's links to its own sections say nothing about what the page is.
        if link.is_notice and link.url not in (page.url, page.final_url)
    }
    return [v for v in crawl.visits if v.url in linked and _is_own_notice(v, crawl)]


def _why_notice_is_unread(crawl: Crawl) -> NotAssessedReason | None:
    """Why part of the notice may not have been read. Until all of it has, nothing in it can be called missing."""
    notices = own_notices(crawl)
    linked = [v for v in crawl.visits if v.purpose in (Purpose.notice, Purpose.policies) and not v.is_missing_status]
    if unread := [v for v in linked if not v.opened]:
        return _why_unread(unread)
    others = [v for v in linked if v.purpose == Purpose.notice and v not in notices]
    hidden = any(
        notice.content.hides_personal_data_text or any(link.is_notice and not link.url for link in notice.links)
        for notice in notices
    )
    return NotAssessedReason.unclear if others or hidden or crawl.unvisited_policies else None


def reachable_notice(check: Check, crawl: Crawl) -> Outcome:
    """A finding needs a home page that clearly loaded and a search that was complete."""
    home = crawl.home
    if reason := _why_home_is_unread(home):
        return check.not_assessed(reason)
    if not home.links:
        return check.not_assessed(NotAssessedReason.unclear)

    links = [
        link
        for page in crawl.pages
        for link in page.links
        if link.is_notice and not (link.url and is_vendor(urlsplit(link.url).netloc, home.host))
    ]
    # A button, or a link back to the home page, may open a pop-up the crawler doesn't see. It has no target.
    targets = {link.url: crawl.visit_to(link.url) if link.url else None for link in links}
    visited = [target for target in targets.values() if target and target is not home]
    if own_notices(crawl):
        return check.passed()

    if links:
        # Some sites send status 404 with a real page, so what may be a notice isn't called missing.
        missing = [t for t in visited if t.is_missing_status and not may_mention_personal_data(t.text)]
        if len(missing) < len(targets):
            unread = [target for target in visited if not target.opened and not target.is_missing_status]
            return check.not_assessed(_why_unread(unread) if unread else NotAssessedReason.unclear)
        broken = ", ".join(f"{target.label} (error {target.status})" for target in missing)
        searched = f"the linked privacy page: {broken}"
        fix = "Restore the privacy notice, or point the link to the page where it is now."
    else:
        policies = [visit for visit in crawl.visits if visit.purpose == Purpose.policies]
        unread = [visit for visit in policies if not visit.opened and not visit.is_missing_status]
        if unread:
            return check.not_assessed(_why_unread(unread))
        if crawl.unvisited_policies:
            return check.not_assessed(NotAssessedReason.unclear)
        searched = "links that mention privacy or data protection, on " + ", ".join(p.label for p in crawl.pages)
        fix = "Publish a privacy notice and link to it from the footer of every page."
    return check.finding(
        title="No privacy notice can be reached from the home page",
        explanation="Visitors can't find out what personal data the site collects or why. From 13 May 2027, a request "
        "for consent to use personal data has to come with a notice that says so.",
        evidence=[Evidence(AbsenceEvidence(kind="absence", url=home.label, searched=searched))],
        fix=fix,
        method=CheckMethod.rule,
    )


MAX_EVIDENCE = 5


@dataclass(frozen=True)
class _ConsentProblem:
    page: Visit
    choice: Choice
    problem: Problem


def fair_consent_in_forms(check: Check, crawl: Crawl) -> Outcome:
    if reason := _why_home_is_unread(crawl.home):
        return check.not_assessed(reason)
    pages = crawl.own_pages
    problems: dict[str, _ConsentProblem] = {}
    doubts: set[Doubt] = set()
    any_forms = False
    for page in pages:
        personal = [form for form in page.content.forms if form.collects_personal_data]
        if not personal:
            continue
        any_forms = True
        # Choices elsewhere on the page may be the next step of a personal form, or part of one built without a form element.
        if any(form.may_ask_unfairly for form in page.content.forms if form not in personal):
            doubts.add(Doubt.unclear)
        for form in personal:
            for choice, result in form.assess():
                if isinstance(result, Doubt):
                    doubts.add(result)
                else:
                    # A newsletter form is often on every page, so report each wording where it was first seen.
                    problems.setdefault(choice.wording, _ConsentProblem(page, choice, result))
            if not is_latin(form.text):
                doubts.add(Doubt.language)

    if problems:
        return _consent_finding(check, list(problems.values()))
    unread = [v for v in crawl.visits if v.purpose == Purpose.form and not v.opened and not v.is_missing_status]
    if doubts:
        return check.not_assessed(
            NotAssessedReason.language if Doubt.language in doubts else NotAssessedReason.unclear
        )
    if unread:
        return check.not_assessed(_why_unread(unread))
    if any(page.content.has_embedded_form for page in pages):
        return check.not_assessed(NotAssessedReason.unclear)
    if not any_forms:
        return check.passed("No form that collects personal data was found on the pages visited")
    return check.passed()


def _consent_finding(check: Check, problems: list[_ConsentProblem]) -> Finding:
    kinds = {p.problem for p in problems}
    if len(kinds) > 1:
        title = "Forms use pre-ticked and bundled consent"
    elif Problem.pre_ticked in kinds:
        title = "A consent box is already ticked"
    else:
        title = "Agreeing to the terms also means agreeing to marketing"
    explanation, fix = [], []
    if Problem.pre_ticked in kinds:
        explanation.append("Visitors agree unless they notice the choice and change it.")
        fix.append("Leave consent boxes unticked, so that visitors tick them themselves.")
    if Problem.bundled in kinds:
        explanation.append("Visitors can't accept the terms without also agreeing to marketing messages.")
        fix.append("Ask for consent to marketing in a separate, unticked box that visitors can leave empty.")
    explanation.append("Consent has to be specific and given by a clear action.")

    # Show the first example of each kind before the others.
    first = [next(p for p in problems if p.problem == kind) for kind in Problem if kind in kinds]
    examples = (first + [p for p in problems if p not in first])[:MAX_EVIDENCE]
    if more := len(problems) - len(examples):
        explanation.append(f"{more} more like the examples below {'was' if more == 1 else 'were'} found.")
    return check.finding(
        title=title,
        explanation=" ".join(explanation),
        evidence=[
            Evidence(
                ElementEvidence(
                    kind="element",
                    url=p.page.label,
                    selector=p.choice.selector,
                    snippet=p.choice.snippet,
                    count=p.choice.count,
                )
            )
            for p in examples
        ],
        fix=" ".join(fix),
        method=CheckMethod.rule,
    )


def _by_rule(rule: Callable[[Check, Crawl], Outcome]) -> Callable[[Check, Crawl, Policy], Awaitable[Outcome]]:
    async def run(check: Check, crawl: Crawl, _: Policy) -> Outcome:
        return rule(check, crawl)

    return run


@dataclass(frozen=True)
class NoticePart:
    """One thing a notice has to say. Small models answer one simple question far better than a compound one."""

    question: Question
    searched: str
    """What was looked for, as the report puts it when nothing was found."""
    missing_title: str
    missing: str


@dataclass(frozen=True)
class NoticeReading:
    """A check the judge decides by reading the privacy notice, one part at a time."""

    parts: list[NoticePart]
    fix: str
    duty: str = "From 13 May 2027, a request for consent has to come with a notice that says so."
    all_missing_title: str | None = None

    async def __call__(self, check: Check, crawl: Crawl, policy: Policy) -> Outcome:
        if not policy.is_found:
            # The first check has already said why. A missing notice is one finding, not several.
            outcome = reachable_notice(check, crawl)
            missing = NotAssessedReason.unreachable
            return check.not_assessed(outcome.reason if isinstance(outcome, NotAssessedCheck) else missing)
        if not policy.is_readable:
            return check.not_assessed(NotAssessedReason.language)

        answers = [(part, await policy.ask(part.question, check.clause_ids)) for part in self.parts]
        gaps = [part for part, answer in answers if answer.verdict == Verdict.absent]
        undecided = [part for part, answer in answers if answer.verdict not in (Verdict.present, Verdict.absent)]
        said = [Evidence(answer.evidence) for _, answer in answers if answer.evidence]
        if not gaps and not undecided:
            return check.passed(evidence=said)
        if not gaps:
            return check.not_assessed(NotAssessedReason.language if policy.has_other_language else NotAssessedReason.unclear)
        if reason := _why_nothing_is_missing(crawl, policy):
            return check.not_assessed(reason)
        # What the notice does say comes first, as the place to add what is missing.
        unsaid = [Evidence(AbsenceEvidence(kind="absence", url=policy.label, searched=part.searched)) for part in gaps]
        is_all_missing = len(gaps) == len(self.parts)
        return check.finding(
            title=self.all_missing_title if is_all_missing and self.all_missing_title else gaps[0].missing_title,
            explanation=" ".join(
                [part.missing for part in gaps]
                + [f"The scan could not tell whether it covers {part.searched}." for part in undecided]
                + [self.duty]
            ),
            evidence=said + unsaid,
            fix=self.fix,
            method=CheckMethod.rule
            if all(answer.by_rule for _, answer in answers if answer.verdict == Verdict.absent)
            else CheckMethod.llm,
        )


def _why_nothing_is_missing(crawl: Crawl, policy: Policy) -> NotAssessedReason | None:
    """Why the notice can't be said to lack something, if part of it wasn't read."""
    if policy.has_other_language:
        return NotAssessedReason.language
    return _why_notice_is_unread(crawl) if policy.is_all_english else NotAssessedReason.unclear


@dataclass(frozen=True)
class ContactSearch:
    """Looks for a contact by its wording on every page, and asks the judge about the notice only if that fails."""

    reading: NoticeReading

    async def __call__(self, check: Check, crawl: Crawl, policy: Policy) -> Outcome:
        notices = own_notices(crawl)
        if contact := find_data_contact(crawl, notices):
            return check.passed(evidence=[Evidence(contact)])
        outcome = await self.reading(check, crawl, policy)
        if isinstance(outcome, Finding) and may_have_contact_elsewhere(crawl, notices):
            return check.not_assessed(NotAssessedReason.unclear)
        return outcome


_WHAT_AND_WHY = "the personal data we collect, such as name, email and phone number, and what we use it for"
_YOUR_CHOICES = "how to withdraw your consent, and how to see, correct or erase your personal data"

# The checks that never need the language model come first, so that their results don't wait for it.
CHECKS = [
    Check(
        id="c1",
        title="A privacy notice can be reached from the home page",
        severity=Severity.high,
        clause_ids=["dpdp-5-1"],
        run=_by_rule(reachable_notice),
    ),
    Check(
        id="c6",
        title="Forms that collect personal data have no pre-ticked or bundled consent",
        severity=Severity.high,
        clause_ids=["dpdp-6-1"],
        run=_by_rule(fair_consent_in_forms),
    ),
    Check(
        id="c2",
        title="The privacy notice says what personal data is collected and what it is used for",
        severity=Severity.high,
        clause_ids=["dpdp-5-1", "dpdpr-3"],
        run=NoticeReading(
            parts=[
                NoticePart(
                    question=Question(
                        "Does the notice name at least one specific kind of personal data that the site collects, "
                        "such as name, email address, phone number or payment details?",
                        topic=_WHAT_AND_WHY,
                    ),
                    searched="the kinds of personal data collected, such as name, email address and phone number",
                    missing_title="The privacy notice doesn't say what personal data is collected",
                    missing="The notice doesn't name the kinds of personal data the site collects, so visitors can't "
                    "know what they are agreeing to share.",
                ),
                NoticePart(
                    question=Question(
                        "Does the notice say at least one specific thing that the collected information is used "
                        "for, such as delivering orders or sending receipts?",
                        topic=_WHAT_AND_WHY,
                    ),
                    searched="what the information is used for, such as delivering orders, payments and support",
                    missing_title="The privacy notice doesn't say what personal data is used for",
                    missing="The notice doesn't say what the site uses personal data for, so visitors can't know what "
                    "they are agreeing to.",
                ),
            ],
            all_missing_title="The privacy notice doesn't say what personal data is collected or why",
            fix="List each kind of personal data with its purpose, for example “Phone number: to send delivery updates”.",
        ),
    ),
    Check(
        id="c3",
        title="The privacy notice explains how to withdraw consent and exercise rights",
        severity=Severity.high,
        clause_ids=["dpdp-5-1", "dpdp-6-4", "dpdpr-3", "dpdpr-14-1"],
        run=NoticeReading(
            parts=[
                NoticePart(
                    question=Question(
                        "Does the notice say how people can withdraw their consent to the use of their personal data, "
                        "such as an email address to write to or a setting to change?",
                        topic=_YOUR_CHOICES,
                        words=pattern(
                            r"\bwithdr[ae]w", r"\brevo(ke|cation)", r"\bopt(ing)?[ -]?out\b", r"\bunsubscribe",
                            r"\b(take|taking) back\b", r"\bchange your mind\b", r"\bcancel\w* (your |the )?(consent|permission)",
                        ),
                    ),
                    searched="how to withdraw consent, such as an email address or a setting",
                    missing_title="The privacy notice doesn't say how to withdraw consent",
                    missing="The notice doesn't say how visitors can take back their consent to the use of their data.",
                ),
                NoticePart(
                    question=Question(
                        "Does the notice say how people can ask to see, correct or erase their personal data, such as "
                        "an email address to write to or a form?",
                        topic=_YOUR_CHOICES,
                        words=pattern(
                            r"\bcorrect(ed|ion|ing)?\b", r"\beras(e|ure|ing)", r"\bdelet(e|ed|ion|ing)\b", r"\brectif",
                            r"\byour (legal |data )?rights\b", r"\bright to\b",
                            r"\b(access|update|modify|amend|remove|review|change|see|copy of)\b[^.]{0,40}\b(data|information|details|profile)\b",
                        ),
                    ),
                    searched="how to ask to see, correct or erase personal data",
                    missing_title="The privacy notice doesn't say how to exercise rights over personal data",
                    missing="The notice doesn't say how visitors can ask to see, correct or erase their data.",
                ),
            ],
            all_missing_title="The privacy notice doesn't say how to withdraw consent or exercise rights",
            fix="Say how visitors can withdraw consent, as easily as they gave it, and how they can ask to see, correct "
            "or erase their data. Name a link or an email address for each.",
        ),
    ),
    Check(
        id="c4",
        title="The privacy notice explains how to complain to the Data Protection Board",
        severity=Severity.medium,
        clause_ids=["dpdp-5-1", "dpdpr-3"],
        run=NoticeReading(
            parts=[
                NoticePart(
                    question=Question(
                        "Does the notice tell people that they can complain to the Data Protection Board of India, "
                        "or how to do so? Complaints to the company or to another authority don't count, and neither do "
                        "reports that the company itself makes to the Board.",
                        topic="complaints to the Data Protection Board of India",
                        # A complaint to a body with another name may be the Board under a wrong one.
                        words=pattern(
                            r"\b(complain|complaints?|grievances?)\b[^.]{0,150}\b(regulator|authority under|protection authority|DPDP"
                            r"|digital personal data)"
                        ),
                        must_name=pattern(r"\bprotection board\b", r"\bDPBI?\b", r"\bthe board\b(?! of directors)"),
                    ),
                    searched="complaints to the Data Protection Board",
                    missing_title="The privacy notice doesn't say how to complain to the Data Protection Board",
                    missing="The notice doesn't tell visitors how they can complain to the Data Protection Board if "
                    "their data is misused.",
                )
            ],
            fix="Say that visitors can complain to the Data Protection Board of India, and how to reach it.",
        ),
    ),
    Check(
        id="c5",
        title="Contact details are published for questions about personal data",
        severity=Severity.medium,
        clause_ids=["dpdp-8-9", "dpdpr-9"],
        run=ContactSearch(
            NoticeReading(
                parts=[
                    NoticePart(
                        question=Question(
                            "Does the notice tell people how to contact the site with questions about their personal "
                            "data or privacy, such as an email address, a phone number or a contact page?",
                            topic="whom to contact with questions about privacy: email address, phone number, officer",
                        ),
                        searched="a contact for questions about personal data, in the notice and on every page visited",
                        missing_title="No contact is published for questions about personal data",
                        missing="Visitors can't find out whom to ask about the use of their data.",
                    )
                ],
                fix="Publish the name or role, email address and phone number of a person who can answer questions "
                "about personal data, in the privacy notice and on the contact page.",
                duty="From 13 May 2027, a site has to publish the contact details of someone who can answer them.",
            )
        ),
    ),
]
