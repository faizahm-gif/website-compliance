import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from anupalan.api import create_app
from anupalan import db
from anupalan.laws import ingest
from anupalan.settings import Settings

SERVER_URL = db.database_url()


@pytest.fixture(scope="session")
def database_url(worker_id):
    """A fresh database on the development Postgres server, separate from the app's own.

    Each parallel test worker gets its own.
    """
    name = "anupalan_test" if worker_id == "master" else f"anupalan_test_{worker_id}"
    with psycopg.connect(SERVER_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    url = make_conninfo(SERVER_URL, dbname=name)
    ingest(url)
    return url


@pytest.fixture
def client(database_url):
    with TestClient(create_app(database_url, Settings(allow_local_sites=True))) as client:
        yield client
