"""The v1 checks. Each has a fixed severity and a fixed list of clauses to cite."""

from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

from anupalan.contract import (
    AbsenceEvidence,
    Area,
    CheckMethod,
    Evidence,
    Finding,
    NotAssessedCheck,
    NotAssessedReason,
    PassedCheck,
    Severity,
)
from anupalan.crawler import Crawl, Purpose, Visit
from anupalan.notice import is_placeholder, is_vendor, may_mention_personal_data, names_site, same_site

Outcome = Finding | PassedCheck | NotAssessedCheck


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    """What is true of a site that passes."""
    severity: Severity
    clause_ids: list[str]
    run: Callable[["Check", Crawl], Outcome]
    area: Area = Area.privacy

    def passed(self) -> PassedCheck:
        return PassedCheck(id=self.id, area=self.area, title=self.title, clause_ids=self.clause_ids)

    def not_assessed(self, reason: NotAssessedReason) -> NotAssessedCheck:
        return NotAssessedCheck(
            id=self.id, area=self.area, title=self.title, clause_ids=self.clause_ids, reason=reason
        )

    def finding(self, *, title: str, explanation: str, evidence: Evidence, fix: str, method: CheckMethod) -> Finding:
        return Finding(
            id=self.id,
            area=self.area,
            severity=self.severity,
            title=title,
            explanation=explanation,
            evidence=[evidence],
            clause_ids=self.clause_ids,
            fix=fix,
            method=method,
        )


def _why_unread(visits: list[Visit]) -> NotAssessedReason:
    return NotAssessedReason.robots if any(v.disallowed for v in visits) else NotAssessedReason.unreachable


def _is_own_notice(visit: Visit, crawl: Crawl) -> bool:
    return (
        visit.opened
        and visit.final_url != crawl.home.final_url
        and visit.reads_as_notice
        and (same_site(visit.host, crawl.home.host) or names_site(visit.text, crawl.home.host))
    )


def reachable_notice(check: Check, crawl: Crawl) -> Outcome:
    """A finding needs a home page that clearly loaded and a search that was complete."""
    home = crawl.home
    if not home.opened:
        return check.not_assessed(_why_unread([home]))
    if not home.text.strip() or not home.links or is_placeholder(home.text):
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
    if any(_is_own_notice(target, crawl) for target in visited):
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
        evidence=Evidence(AbsenceEvidence(kind="absence", url=home.label, searched=searched)),
        fix=fix,
        method=CheckMethod.rule,
    )


CHECKS = [
    Check(
        id="c1",
        title="A privacy notice can be reached from the home page",
        severity=Severity.high,
        clause_ids=["dpdp-5-1"],
        run=reachable_notice,
    ),
]
