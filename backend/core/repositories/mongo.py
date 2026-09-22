from datetime import UTC, datetime

from bson import ObjectId
from django.conf import settings
from pymongo import ASCENDING, MongoClient

client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=3000)
db = client[settings.MONGO_DB_NAME]


def now():
    return datetime.now(UTC)


def oid(value):
    return ObjectId(value)


def serialize(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [serialize(item) for item in value]
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    return value


def ensure_indexes():
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.subjects.create_index([("owner_id", ASCENDING), ("created_at", ASCENDING)])
    db.tests.create_index([("owner_id", ASCENDING), ("created_at", ASCENDING)])
    db.results.create_index([("owner_id", ASCENDING), ("created_at", ASCENDING)])
    db.audit.create_index([("created_at", ASCENDING)])
