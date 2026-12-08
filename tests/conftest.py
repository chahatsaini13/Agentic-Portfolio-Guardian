"""Test safety net: no test may ever talk to a real database.

If DATABASE_URL is set in the shell that runs pytest (for example the Neon
URL), the older file-based tests would otherwise write to that database.
Tests that need a database set their own sqlite:/// URL after this runs.
"""

import pytest


@pytest.fixture(autouse=True)
def _no_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
