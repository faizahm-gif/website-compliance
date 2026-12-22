"""The law store: loads the gazette text into Postgres and reads it back.

Load or refresh it with `python -m anupalan.laws`.
"""

from dataclasses import replace
from functools import cache

import psycopg
from psycopg.rows import dict_row

from anupalan.contract import Area, Clause, Law, LawId
from anupalan.db import create_schema, database_url
from anupalan.gazette import Provision, act_provisions, rules_provisions

# G.S.R. 892(E), published 11 December 2025, corrects the Rules. These are the
# corrections that fall outside the schedules: (rule, sub-rule, printed, corrected).
RULES_CORRIGENDA = [
    (1, 3, "of this Gazette", "in the Official Gazette"),
    (1, 4, "of this Gazette", "in the Official Gazette"),
    (13, None, "Ministries or Department of", "Ministries or Departments of"),
    (23, None, "given in such.", "given in such order."),
]


def _corrected(provisions: list[Provision]) -> list[Provision]:
    provisions = list(provisions)
    for number, sub, printed, corrected in RULES_CORRIGENDA:
        matches = [
            i
            for i, p in enumerate(provisions)
            if p.number == number and sub in (None, p.sub) and printed in p.text
        ]
        if len(matches) != 1:
            raise ValueError(f"Correction to rule {number} matched {len(matches)} provisions: {printed!r}")
        i = matches[0]
        provisions[i] = replace(provisions[i], text=provisions[i].text.replace(printed, corrected))
    return provisions


def _clauses(law_id: LawId, id_prefix: str, ref_prefix: str, provisions: list[Provision]) -> list[Clause]:
    return [
        Clause(
            id=f"{id_prefix}-{p.number}" + (f"-{p.sub}" if p.sub else ""),
            law_id=law_id,
            ref=f"{ref_prefix} {p.number}" + (f"({p.sub})" if p.sub else ""),
            heading=p.heading,
            text=p.text,
        )
        for p in provisions
    ]


@cache
def gazette_laws() -> list[Law]:
    """The laws v1 checks, parsed from the gazette PDFs.

    Commencement: G.S.R. 843(E) for the Act and rule 1 for the Rules, both in the
    Gazette of 13 November 2025. Eighteen months from then is 13 May 2027.
    """
    return [
        Law(
            id=LawId.dpdp_act_2023,
            short_name="DPDP Act 2023",
            title="Digital Personal Data Protection Act, 2023",
            jurisdiction="India",
            version_date="2023-08-11",
            version_note="As published in the Gazette of India. "
            "In force since 13 November 2025: ss. 1(2), 2, 18 to 26, 35, 38 to 43, and 44(1) and (3). "
            "Since 13 November 2026: ss. 6(9) and 27(1)(d). "
            "From 13 May 2027: most other provisions, including every duty checked here. "
            "An October 2026 order, reported to correct ss. 9 and 10, is not included.",
            areas=[Area.privacy],
            source_url="https://www.meity.gov.in/static/uploads/2024/02/Digital-Personal-Data-Protection-Act-2023-1.pdf",
            clauses=_clauses(LawId.dpdp_act_2023, "dpdp", "s.", act_provisions()),
        ),
        Law(
            id=LawId.dpdp_rules_2025,
            short_name="DPDP Rules 2025",
            title="Digital Personal Data Protection Rules, 2025",
            jurisdiction="India",
            version_date="2025-11-13",
            version_note="As published in the Gazette of India, with the corrections of December 2025. "
            "In force since 13 November 2025: rr. 1, 2 and 17 to 21. Since 13 November 2026: r. 4. "
            "From 13 May 2027: the other rules, including every rule checked here.",
            areas=[Area.privacy],
            source_url="https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf",
            clauses=_clauses(LawId.dpdp_rules_2025, "dpdpr", "r.", _corrected(rules_provisions())),
        ),
    ]


def ingest(url: str) -> list[Law]:
    """Replace the stored laws with the gazette text, in one transaction."""
    laws = gazette_laws()
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        create_schema(conn)
        cur.execute("DELETE FROM laws")
        for position, law in enumerate(laws):
            cur.execute(
                "INSERT INTO laws (id, position, short_name, title, jurisdiction, version_date, version_note, "
                "areas, source_url) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (law.id, position, law.short_name, law.title, law.jurisdiction, law.version_date, law.version_note,
                 [str(area) for area in law.areas], law.source_url),
            )  # fmt: skip
            cur.executemany(
                "INSERT INTO clauses (id, law_id, position, ref, heading, text) VALUES (%s, %s, %s, %s, %s, %s)",
                [(c.id, law.id, i, c.ref, c.heading, c.text) for i, c in enumerate(law.clauses)],
            )
    return laws


def stored_laws(conn: psycopg.Connection) -> list[Law]:
    with conn.cursor(row_factory=dict_row) as cur:
        clauses: dict[str, list[Clause]] = {}
        for row in cur.execute("SELECT id, law_id, ref, heading, text FROM clauses ORDER BY position"):
            clauses.setdefault(row["law_id"], []).append(Clause(**row))
        rows = cur.execute(
            "SELECT id, short_name, title, jurisdiction, version_date, version_note, areas, source_url "
            "FROM laws ORDER BY position"
        ).fetchall()
    return [Law(**row, clauses=clauses[row["id"]]) for row in rows]


if __name__ == "__main__":
    for law in ingest(database_url()):
        print(f"{law.title}: {len(law.clauses)} clauses stored")
