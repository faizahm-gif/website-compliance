import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from anupalan.api import create_app
from anupalan import db
from anupalan.judge import Judgement
from anupalan.laws import ingest
from anupalan.settings import Settings

LOCAL = Settings(allowed_local_hosts=frozenset({"127.0.0.1", "localhost"}), delay_seconds=0, max_running_scans=6)
SERVER_URL = db.database_url()


@pytest.fixture(scope="session")
def database_url(worker_id, testrun_uid):
    """A fresh database on the development Postgres server, separate from the app's own.

    Loading the laws is slow, so the first test worker of a run does it once in a
    template database, and each worker gets a copy. Runs at the same time need
    different values of ANUPALAN_TEST_RUN, or they would delete each other's databases.
    """
    prefix = f"anupalan_test{os.environ.get('ANUPALAN_TEST_RUN', '')}"
    template, name = f"{prefix}_template", f"{prefix}_{worker_id}"
    with psycopg.connect(SERVER_URL, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(20231108)")  # Released when the connection closes.
        loaded_by = conn.execute(
            "SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = %s", (template,)
        ).fetchone()
        if loaded_by != (testrun_uid,):
            conn.execute(f"DROP DATABASE IF EXISTS {template} WITH (FORCE)")
            conn.execute(f"CREATE DATABASE {template}")
            ingest(make_conninfo(SERVER_URL, dbname=template))
            conn.execute(sql.SQL("COMMENT ON DATABASE {} IS {}").format(sql.Identifier(template), testrun_uid))
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name} TEMPLATE {template}")
    return make_conninfo(SERVER_URL, dbname=name)


def quote_the_answer(question, passages):
    """Finds a line about the subject of the question, or else quotes the start of the notice."""
    subject = next((s for s in ("withdraw", "erase", "Board") if s in question), "")
    lines = [line for passage in passages for line in passage.splitlines()]
    return {"verdict": "present", "quote": next((line for line in lines if subject and subject in line), " ".join(passages[0].split()[:8]))}


class FakeJudge:
    """Stands in for the language model. Tests set `answer`, a function of the question and the passages."""

    def __init__(self):
        self.answer = quote_the_answer

    async def judge(self, question, clauses, passages):
        answer = self.answer(question, passages)
        if isinstance(answer, Exception):
            raise answer
        return Judgement(**{"quote": "", "reason": "Scripted by the test.", **answer})


@pytest.fixture
def judge():
    return FakeJudge()


@pytest.fixture
def client(database_url, judge):
    with TestClient(create_app(database_url, LOCAL, judge)) as client:
        yield client
