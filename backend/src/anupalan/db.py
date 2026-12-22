"""Postgres connection and schema."""

import os

import psycopg

# Not "localhost": on Windows that tries IPv6 first and adds two seconds to every connection.
DEFAULT_DATABASE_URL = "postgresql://anupalan:anupalan@127.0.0.1:5432/anupalan"


def database_url() -> str:
    return os.environ.get("ANUPALAN_DATABASE_URL", DEFAULT_DATABASE_URL)


SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS laws (
    id text PRIMARY KEY,
    position int NOT NULL,
    short_name text NOT NULL,
    title text NOT NULL,
    jurisdiction text NOT NULL,
    version_date text NOT NULL,
    version_note text NOT NULL,
    areas text[] NOT NULL,
    source_url text NOT NULL
);
CREATE TABLE IF NOT EXISTS clauses (
    id text PRIMARY KEY,
    law_id text NOT NULL REFERENCES laws ON DELETE CASCADE,
    position int NOT NULL,
    ref text NOT NULL,
    heading text NOT NULL,
    text text NOT NULL
);
CREATE TABLE IF NOT EXISTS scans (
    id text PRIMARY KEY,
    status text NOT NULL,
    document jsonb NOT NULL
);
ALTER TABLE scans ADD COLUMN IF NOT EXISTS evidence jsonb;
CREATE TABLE IF NOT EXISTS policy_passages (
    scan_id text NOT NULL REFERENCES scans ON DELETE CASCADE,
    position int NOT NULL,
    text text NOT NULL,
    embedding vector(384) NOT NULL,
    PRIMARY KEY (scan_id, position)
);
"""


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
