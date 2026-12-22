import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """Tests require PostgreSQL 16/17 with the btree_gist extension.

    Use Docker Compose or a local PostgreSQL and set TEST_DATABASE_URL.
    The embedded pgserver build does not include btree_gist.
    """
    external = os.getenv("TEST_DATABASE_URL")
    if not external:
        pytest.exit(
            "TEST_DATABASE_URL is required (PostgreSQL 16/17 with btree_gist). "
            "Example: postgresql+asyncpg://postgres@127.0.0.1:5432/miza_test",
            returncode=2,
        )
    yield external


@pytest.fixture(scope="session", autouse=True)
def migrated_database(database_url: str) -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(config, "head")
