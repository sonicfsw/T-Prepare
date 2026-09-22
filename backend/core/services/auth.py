from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.utils.crypto import get_random_string
from bson import ObjectId
from bson.errors import InvalidId

from core.repositories.mongo import db, now, serialize
from core.services.audit import audit

TOKEN_SALT = "tprepare.session"


def public_user(user):
    data = serialize(user)
    data.pop("password", None)
    data["id"] = data.pop("_id")
    return data


def validate_password(password):
    if len(password) < 8:
        raise ValueError("Пароль должен содержать не менее 8 символов.")
    if not any(ch.isdigit() for ch in password) or not any(ch.isalpha() for ch in password):
        raise ValueError("Пароль должен содержать буквы и цифры.")


def create_token(user):
    return signing.dumps(
        {"user_id": str(user["_id"]), "nonce": get_random_string(16)},
        salt=TOKEN_SALT,
    )


def register_user(username, email, password):
    email = email.strip().lower()
    username = username.strip()
    if not username:
        raise ValueError("Введите имя пользователя.")
    if "@" not in email:
        raise ValueError("Введите корректную почту.")
    validate_password(password)

    role = "admin" if db.users.count_documents({}) == 0 else "student"
    user = {
        "username": username,
        "email": email,
        "password": make_password(password),
        "role": role,
        "created_at": now(),
        "updated_at": now(),
        "is_active": True,
    }
    result = db.users.insert_one(user)
    user["_id"] = result.inserted_id
    audit("auth.register", user_id=str(user["_id"]), details={"email": email, "role": role})
    return public_user(user)


def get_or_create_social_user(django_user, provider="google"):
    email = (django_user.email or "").strip().lower()
    username = (django_user.get_full_name() or django_user.username or email.split("@")[0]).strip()
    if not email:
        audit("auth.social_login_failed", details={"provider": provider, "reason": "missing_email"})
        raise ValueError("OAuth-провайдер не передал почту пользователя.")

    user = db.users.find_one({"email": email})
    if user:
        if not user.get("is_active", True):
            audit(
                "auth.social_login_failed",
                user_id=str(user["_id"]),
                details={"email": email, "provider": provider, "reason": "inactive_user"},
            )
            raise ValueError("Учетная запись отключена.")
        db.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"auth_provider": provider, "updated_at": now()}},
        )
        user["auth_provider"] = provider
        user["updated_at"] = now()
        audit("auth.social_login_success", user_id=str(user["_id"]), details={"email": email, "provider": provider})
        return {"token": create_token(user), "user": public_user(user)}

    role = "admin" if db.users.count_documents({}) == 0 else "student"
    user = {
        "username": username or email,
        "email": email,
        "password": make_password(get_random_string(32)),
        "role": role,
        "auth_provider": provider,
        "created_at": now(),
        "updated_at": now(),
        "is_active": True,
    }
    result = db.users.insert_one(user)
    user["_id"] = result.inserted_id
    audit("auth.social_register", user_id=str(user["_id"]), details={"email": email, "role": role, "provider": provider})
    audit("auth.social_login_success", user_id=str(user["_id"]), details={"email": email, "provider": provider})
    return {"token": create_token(user), "user": public_user(user)}


def update_user_profile(user, username=None, email=None):
    update = {"updated_at": now()}

    if username is not None:
        username = username.strip()
        if not username:
            raise ValueError("Введите имя пользователя.")
        update["username"] = username

    if email is not None:
        email = email.strip().lower()
        if "@" not in email:
            raise ValueError("Введите корректную почту.")
        duplicate = db.users.find_one({"email": email, "_id": {"$ne": user["_id"]}})
        if duplicate:
            raise ValueError("Пользователь с такой почтой уже существует.")
        update["email"] = email

    db.users.update_one({"_id": user["_id"]}, {"$set": update})
    user.update(update)
    audit("auth.profile_update", user_id=str(user["_id"]), details={"updated": list(update.keys())})
    return public_user(user)


def change_user_password(user, current_password, new_password):
    if not check_password(current_password, user["password"]):
        audit("auth.password_change_failed", user_id=str(user["_id"]))
        raise ValueError("Текущий пароль указан неверно.")
    validate_password(new_password)

    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"password": make_password(new_password), "updated_at": now()}},
    )
    audit("auth.password_change", user_id=str(user["_id"]))
    return {"status": "ok"}


def login_user(email, password):
    email = email.strip().lower()
    user = db.users.find_one({"email": email, "is_active": True})
    if not user or not check_password(password, user["password"]):
        audit("auth.login_failed", details={"email": email})
        raise ValueError("Неверная почта или пароль.")
    token = create_token(user)
    audit("auth.login_success", user_id=str(user["_id"]), details={"email": email})
    return {"token": token, "user": public_user(user)}


def user_from_token(token):
    if not token:
        return None
    try:
        payload = signing.loads(token, salt=TOKEN_SALT, max_age=60 * 60 * 24)
    except signing.BadSignature:
        return None
    try:
        user_id = ObjectId(payload["user_id"])
    except (InvalidId, KeyError):
        return None
    return db.users.find_one({"_id": user_id, "is_active": True})
