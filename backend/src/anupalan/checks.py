"""The v1 checks. Each has a fixed severity and a fixed list of clauses to cite."""

from collections.abc import Callable
from dataclasses import dataclass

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
from anupalan.crawler import Evidence as Crawl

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


def reachable_notice(check: Check, crawl: Crawl) -> Outcome:
    if not crawl.home.opened:
        return check.not_assessed(NotAssessedReason.unreachable)
    links = [link for page in crawl.pages for link in page.links if link.is_notice]
    # A link without an address, or back to the home page, may open a pop-up the crawler doesn't see.
    targets = {link.url: crawl.visit_to(link.url) for link in links}
    visited = [target for target in targets.values() if target and target is not crawl.home]
    if any(target.opened for target in visited):
        return check.passed()

    missing = [target for target in visited if target.status in (404, 410)]
    if links and len(missing) == len(targets):
        broken = ", ".join(f"{target.label} (error {target.status})" for target in missing)
        searched = f"the linked privacy page: {broken}"
        fix = "Restore the privacy notice, or point the link to the page where it is now."
    elif links:
        return check.not_assessed(NotAssessedReason.unreachable if visited else NotAssessedReason.unclear)
    else:
        searched = f"links that mention privacy or data protection, on the pages visited ({len(crawl.pages)})"
        fix = "Publish a privacy notice and link to it from the footer of every page."
    return check.finding(
        title="No privacy notice can be reached from the home page",
        explanation="Visitors can't find out what personal data the site collects or why. From 13 May 2027, a request "
        "for consent to use personal data has to come with a notice that says so.",
        evidence=Evidence(AbsenceEvidence(kind="absence", url=crawl.home.label, searched=searched)),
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
