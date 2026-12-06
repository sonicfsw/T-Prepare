import os
from uuid import uuid4

import mongomock
import pytest
from pymongo import MongoClient

from core import views
from core.repositories import mongo
from core.services import audit, auth


@pytest.fixture(autouse=True)
def mongo_db(monkeypatch):
    uri = os.environ.get("TPREPARE_TEST_MONGO_URI")
    client = MongoClient(uri, serverSelectionTimeoutMS=5000) if uri else mongomock.MongoClient()
    database = client[f"tprepare_test_{uuid4().hex}"]
    try:
        for module in (mongo, views, audit, auth):
            monkeypatch.setattr(module, "db", database)
        monkeypatch.setattr(views, "_mongo_indexes_ready", False)
        yield database
    finally:
        client.drop_database(database.name)
        client.close()


def pytest_collection_modifyitems(items):
    for item in items:
        integration = "client" in item.fixturenames or "accounts" in item.fixturenames
        item.add_marker(pytest.mark.integration if integration else pytest.mark.unit)
        item.user_properties.append(("kind", "integration" if integration else "unit"))
