import os
import pathlib

import pytest
from fastapi.testclient import TestClient

TEST_DB_PATH = pathlib.Path(__file__).parent / "test.db"

# Must be set before any `app.*` module is imported: settings are read once
# at import time (app.config.get_settings is lru_cache'd) and several modules
# instantiate Settings() at module load. Tests use in-memory rate-limit
# storage so they don't depend on a real Redis instance being available.
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only"
os.environ["REDIS_URL"] = "memory://"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"

from app import models  # noqa: E402  (registers tables on Base.metadata)
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_state():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    limiter.reset()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
