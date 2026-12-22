"""GET /api/laws serves the gazette text. Expected wording was read from the gazette PDFs."""

import re

import pytest

from anupalan.laws import ingest


@pytest.fixture
def laws(client):
    response = client.get("/api/laws")
    assert response.status_code == 200
    return {law["id"]: law for law in response.json()}


@pytest.fixture
def clauses(laws):
    return {c["id"]: c for law in laws.values() for c in law["clauses"]}


def test_serves_the_act_and_the_rules_with_their_versions(laws):
    assert list(laws) == ["dpdp-act-2023", "dpdp-rules-2025"]
    assert laws["dpdp-act-2023"]["versionDate"] == "2023-08-11"
    assert laws["dpdp-rules-2025"]["versionDate"] == "2025-11-13"
    for law in laws.values():
        assert "13 May 2027" in law["versionNote"]
        assert law["sourceUrl"].startswith("https://www.meity.gov.in/")


def test_every_section_and_rule_is_stored_in_order(laws):
    def numbers(law_id):
        found = [int(re.match(r"[sr]\. (\d+)", c["ref"])[1]) for c in laws[law_id]["clauses"]]
        assert found == sorted(found)
        return sorted(set(found))

    assert numbers("dpdp-act-2023") == list(range(1, 45))
    assert numbers("dpdp-rules-2025") == list(range(1, 24))


@pytest.mark.parametrize(
    ("clause_id", "ref", "heading", "wording"),
    [
        ("dpdp-5-1", "s. 5(1)", "Notice.", "the manner in which the Data Principal may make a complaint to the Board"),
        ("dpdp-6-1", "s. 6(1)", "Consent.", "shall be free, specific, informed, unconditional and unambiguous"),
        ("dpdp-6-4", "s. 6(4)", "Consent.", "the right to withdraw her consent at any time"),
        ("dpdp-8-9", "s. 8(9)", "General obligations of Data Fiduciary.", "contact information of a Data Protection Officer"),
        ("dpdp-11-1", "s. 11(1)", "Right to access information about personal data.", "a summary of personal data"),
        ("dpdp-12-1", "s. 12(1)", "Right to correction and erasure of personal data.", "correction, completion, updating and erasure"),
        ("dpdp-13-1", "s. 13(1)", "Right of grievance redressal.", "readily available means of grievance redressal"),
        ("dpdpr-3", "r. 3", "Notice given by Data Fiduciary to Data Principal", "an itemised description of such personal data"),
        ("dpdpr-14-1", "r. 14(1)", "Rights of Data Principals", "the means using which a Data Principal may make a request"),
        ("dpdpr-9", "r. 9", "Contact information of person to answer questions about processing", "prominently publish on its website or app"),
    ],
)
def test_clauses_cited_by_the_v1_checks(clauses, clause_id, ref, heading, wording):
    clause = clauses[clause_id]
    assert (clause["ref"], clause["heading"]) == (ref, heading)
    assert wording in clause["text"].replace("\n", " ")


def test_version_notes_say_what_is_in_force_and_what_is_missing(laws):
    act, rules = laws["dpdp-act-2023"]["versionNote"], laws["dpdp-rules-2025"]["versionNote"]
    assert "13 November 2026: ss. 6(9) and 27(1)(d)" in act
    assert "13 November 2026: r. 4" in rules
    assert "October 2026 order" in act


def test_explanations_and_cases_start_on_their_own_line(clauses):
    for clause_id in ("dpdp-7", "dpdp-9-1", "dpdp-17-1", "dpdp-17-3"):
        assert "\nExplanation" in clauses[clause_id]["text"], clause_id
    assert "\nCase 2" in clauses["dpdpr-10-2"]["text"]
    assert "\n“(j)" in clauses["dpdp-44-3"]["text"]


def test_a_sub_section_across_a_page_break_has_no_margin_notes_or_page_headers(clauses):
    text = clauses["dpdp-11-2"]["text"].replace("\n", " ")
    assert text.endswith(
        "where such sharing is pursuant to a request made in writing by such other Data Fiduciary for the purpose of "
        "prevention or detection or investigation of offences or cyber incidents, or for prosecution or punishment of offences."
    )
    everything = " ".join(c["text"] for c in clauses.values())
    assert "GAZETTE OF INDIA EXTRAORDINARY" not in everything
    assert "CHAPTER" not in everything


def test_headings_leave_out_the_citations_printed_in_the_margin(clauses):
    assert clauses["dpdp-25"]["heading"] == "Members and officers to be public servants."
    assert clauses["dpdp-44-1"]["heading"] == "Amendments to certain Acts."


def test_the_rules_include_the_december_2025_corrigenda(clauses):
    assert "eighteen months after the date of publication in the Official Gazette" in clauses["dpdpr-1-4"]["text"].replace("\n", " ")


def test_ingesting_again_changes_nothing(client, database_url):
    before = client.get("/api/laws").json()
    ingest(database_url)
    assert client.get("/api/laws").json() == before
