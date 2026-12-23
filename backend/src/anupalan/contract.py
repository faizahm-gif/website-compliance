"""The API contract shared with the frontend.

These models are the source of truth. `frontend/src/lib/types.ts` is generated
from them by `python -m anupalan.schema` (run `npm run gen:types` in frontend/).
"""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel
from pydantic.alias_generators import to_camel


class Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class Area(StrEnum):
    privacy = "privacy"
    cookies = "cookies"
    accessibility = "accessibility"
    ecommerce = "ecommerce"


class Severity(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"


class CheckMethod(StrEnum):
    rule = "rule"
    llm = "llm"


class LawId(StrEnum):
    dpdp_act_2023 = "dpdp-act-2023"
    dpdp_rules_2025 = "dpdp-rules-2025"
    gdpr = "gdpr"
    eprivacy = "eprivacy"
    wcag_22 = "wcag-22"
    ecom_rules_2020 = "ecom-rules-2020"


class Clause(Model):
    id: str
    law_id: LawId
    ref: str = Field(description='How the clause is cited, e.g. "s. 6(4)" or "Art. 13(2)(a)".')
    heading: str
    text: str = Field(description="Excerpt of the clause text as stored in the knowledge base.")


class Law(Model):
    id: LawId
    short_name: str
    title: str
    jurisdiction: str
    version_date: str = Field(description="Date of the text version stored in the knowledge base.")
    version_note: str
    areas: list[Area]
    source_url: str
    clauses: list[Clause]


class TextEvidence(Model):
    kind: Literal["text"]
    url: str
    excerpt: str
    marks: list[str] = Field(description="Substrings of the excerpt to highlight. Each appears in it word for word.")


class AbsenceEvidence(Model):
    kind: Literal["absence"]
    url: str
    searched: str


class ObservedRequest(Model):
    host: str
    fired_before_consent: bool
    purpose: str


class RequestEvidence(Model):
    kind: Literal["request"]
    url: str
    requests: list[ObservedRequest]


class ElementEvidence(Model):
    kind: Literal["element"]
    url: str
    selector: str
    snippet: str
    count: int


class Evidence(
    RootModel[
        Annotated[
            TextEvidence | AbsenceEvidence | RequestEvidence | ElementEvidence,
            Field(discriminator="kind"),
        ]
    ]
):
    pass


class Finding(Model):
    id: str
    area: Area
    severity: Severity
    title: str
    explanation: str = Field(description="The gap, in plain language.")
    evidence: list[Evidence]
    clause_ids: list[str] = Field(min_length=1, description="Citation required: at least one clause.")
    fix: str
    method: CheckMethod


class PassedCheck(Model):
    id: str
    area: Area
    title: str
    clause_ids: list[str]
    evidence: list[Evidence] = []
    """The words a language model relied on, so that a reader can judge them. Rules leave it empty."""


class NotAssessedReason(StrEnum):
    unclear = "unclear"
    language = "language"
    robots = "robots"
    unreachable = "unreachable"
    model = "model"
    """The language model or the search model failed, which says nothing about the site."""


class NotAssessedCheck(Model):
    """A check with no verdict. Shown as "needs human review", never as a violation."""

    id: str
    area: Area
    title: str
    clause_ids: list[str]
    reason: NotAssessedReason


class AgentId(StrEnum):
    crawler = "crawler"
    privacy = "privacy"
    cookies = "cookies"
    accessibility = "accessibility"
    ecommerce = "ecommerce"
    report = "report"


class AgentStatus(StrEnum):
    queued = "queued"
    running = "running"
    done = "done"
    skipped = "skipped"
    failed = "failed"


class AgentRun(Model):
    agent: AgentId
    status: AgentStatus
    note: str | None = None


class LogLine(Model):
    at: int = Field(description="Unix time in milliseconds.")
    agent: AgentId | Literal["orchestrator"]
    text: str


class ScanStatus(StrEnum):
    running = "running"
    complete = "complete"
    failed = "failed"


class Scan(Model):
    id: str
    url: str
    law_ids: list[LawId]
    started_at: int = Field(description="Unix time in milliseconds.")
    finished_at: int | None = Field(default=None, description="Unix time in milliseconds.")
    status: ScanStatus
    agents: list[AgentRun]
    log: list[LogLine]
    pages_visited: list[str]
    findings: list[Finding]
    passed: list[PassedCheck]
    not_assessed: list[NotAssessedCheck]
    is_sample: bool | None = None


class ScanRequest(Model):
    url: str
    law_ids: list[LawId]


class ScanCreated(Model):
    id: str


CONTRACT_MODELS: list[type[BaseModel]] = [Law, Scan, ScanRequest, ScanCreated]
