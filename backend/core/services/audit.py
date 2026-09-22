from core.repositories.mongo import db, now, serialize


def audit(event, user_id=None, details=None, request=None):
    record = {
        "event": event,
        "user_id": user_id,
        "details": details or {},
        "created_at": now(),
    }
    if request:
        record["ip"] = request.META.get("REMOTE_ADDR")
        record["user_agent"] = request.META.get("HTTP_USER_AGENT", "")
    db.audit.insert_one(record)


def list_audit(limit=100):
    return [serialize(item) for item in db.audit.find().sort("created_at", -1).limit(limit)]
