import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from anupalan.api import create_app
from anupalan import db
from anupalan.laws import ingest
from anupalan.settings import Settings

LOCAL = Settings(allowed_local_hosts=frozenset({"127.0.0.1", "localhost"}), delay_seconds=0, max_running_scans=6)
SERVER_URL = db.database_url()


@pytest.fixture(scope="session")
def database_url(worker_id, testrun_uid):
    """A fresh database on the development Postgres server, separate from the app's own.

    Loading the laws is slow, so the first test worker of a run does it once in a
    template database, and each worker gets a copy.
    """
    template, name = "anupalan_test_template", f"anupalan_test_{worker_id}"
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


@pytest.fixture
def client(database_url):
    with TestClient(create_app(database_url, LOCAL)) as client:
        yield client
