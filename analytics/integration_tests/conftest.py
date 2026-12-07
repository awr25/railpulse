"""Shared fixtures for analytical warehouse integration tests."""

from __future__ import annotations

import os

from pathlib import Path

import duckdb
import pytest


@pytest.fixture(scope="session")
def warehouse():
    """Connect to the isolated synthetic analytical warehouse."""

    root_value = os.environ.get("RAILPULSE_ROOT")
    db_value = os.environ.get("RAILPULSE_ANALYTICS_DB")

    if not root_value or not db_value:
        pytest.fail(
            "Set RAILPULSE_ROOT and RAILPULSE_ANALYTICS_DB "
            "before running analytical integration tests."
        )

    root = Path(root_value).resolve()
    db_path = Path(db_value).resolve()

    project_root = Path(__file__).resolve().parents[2]

    if (
        root == project_root
        or root in project_root.parents
        or project_root in root.parents
    ):
        pytest.fail(
            "Integration tests require an isolated "
            "synthetic data root."
        )

    if not db_path.is_relative_to(root):
        pytest.fail(
            "The test database must be inside the "
            "synthetic data root."
        )

    if not db_path.is_file():
        pytest.fail(
            f"Synthetic warehouse not found: {db_path}. "
            "Generate synthetic data and run dbt build first."
        )

    with duckdb.connect(
        str(db_path),
        read_only=True,
    ) as connection:

        synthetic_count = connection.execute("""
            select count(*)
            from fct_services
            where rid like 'SYN-%'
        """).fetchall()[0][0]

        if synthetic_count != 12:
            pytest.fail(
                "The warehouse does not contain the "
                "expected synthetic services."
            )

        yield connection


@pytest.fixture
def query(warehouse):
    """Execute SQL and return records as dictionaries."""

    def execute(
        sql: str,
        parameters: list | None = None,
    ) -> list[dict]:

        result = warehouse.execute(
            sql,
            parameters or [],
        )

        columns = [
            column[0]
            for column in result.description
        ]

        return [
            dict(zip(columns, row))
            for row in result.fetchall()
        ]

    return execute


@pytest.fixture
def query_one(query):
    """Execute a query expected to return exactly one row."""

    def execute(
        sql: str,
        parameters: list | None = None,
    ) -> dict:

        rows = query(sql, parameters)

        assert len(rows) == 1, (
            f"Expected one row, received {len(rows)}"
        )

        return rows[0]

    return execute