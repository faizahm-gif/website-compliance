import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from anupalan.api import create_app
from anupalan.db import DEFAULT_DATABASE_URL
from anupalan.laws import ingest

SERVER_URL = os.environ.get("ANUPALAN_DATABASE_URL", DEFAULT_DATABASE_URL)
TEST_DB = "anupalan_test"


@pytest.fixture(scope="session")
def database_url():
    """A fresh database on the development Postgres server, separate from the app's own."""
    with psycopg.connect(SERVER_URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {TEST_DB}")
    url = make_conninfo(SERVER_URL, dbname=TEST_DB)
    ingest(url)
    return url


@pytest.fixture
def client(database_url):
    with TestClient(create_app(database_url)) as client:
        yield client
