import json
from random import sample, shuffle

from bson.errors import InvalidId
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from core.repositories.mongo import db, ensure_indexes, now, oid, serialize
from core.services.audit import audit, list_audit
from core.services.auth import (
    change_user_password,
    get_or_create_social_user,
    login_user,
    public_user,
    register_user,
    update_user_profile,
    user_from_token,
)
from core.services.documents import normalize_questions, parse_uploaded_questions
from core.services.generation import generate_answers

_mongo_indexes_ready = False


def ensure_mongo_indexes():
    global _mongo_indexes_ready
    if _mongo_indexes_ready:
        return
    ensure_indexes()
    _mongo_indexes_ready = True


def json_body(request):
    if not request.body:
        return {}
    return json.loads(request.body.decode("utf-8"))


def response(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"ensure_ascii": False})


def current_user(request):
    header = request.headers.get("Authorization", "")
    token = header.removeprefix("Bearer ").strip()
    return user_from_token(token)


def require_user(request):
    ensure_mongo_indexes()
    user = current_user(request)
    if not user:
        return None, response({"message": "Необходимо войти в систему."}, 401)
    return user, None


def require_admin(request):
    user, error = require_user(request)
    if error:
        return None, error
    if user.get("role") != "admin":
        audit("access.denied_admin", user_id=str(user["_id"]), request=request)
        return None, response({"message": "Недостаточно прав."}, 403)
    return user, None


def can_access_subject(user, subject):
    return user.get("role") == "admin" or subject.get("owner_id") == str(user["_id"])


def can_access_item(user, item):
    return user.get("role") == "admin" or item.get("owner_id") == str(user["_id"])


@require_http_methods(["GET"])
def health(request):
    return response({"status": "ok"})


@csrf_exempt
@require_http_methods(["POST"])
def register(request):
    try:
        ensure_mongo_indexes()
        data = json_body(request)
        user = register_user(data.get("username", ""), data.get("email", ""), data.get("password", ""))
        return response({"user": user}, 201)
    except Exception as exc:
        return response({"message": str(exc)}, 400)


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    try:
        ensure_mongo_indexes()
        data = json_body(request)
        return response(login_user(data.get("email", ""), data.get("password", "")))
    except Exception as exc:
        return response({"message": str(exc)}, 401)


@csrf_exempt
@require_http_methods(["GET"])
def me(request):
    user, error = require_user(request)
    if error:
        return error
    return response({"user": public_user(user)})


@csrf_exempt
@require_http_methods(["POST"])
def logout(request):
    user = current_user(request)
    if user:
        audit("auth.logout", user_id=str(user["_id"]), request=request)
    return response({"status": "ok"})


@csrf_exempt
@require_http_methods(["GET"])
def social_session(request):
    ensure_mongo_indexes()
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        audit("auth.social_session_failed", details={"reason": "missing_allauth_session"}, request=request)
        return response({"message": "OAuth-сессия не найдена. Повторите вход через Google."}, 401)
    try:
        return response(get_or_create_social_user(request.user, provider="google"))
    except Exception as exc:
        return response({"message": str(exc)}, 400)


@csrf_exempt
@require_http_methods(["PUT"])
def profile(request):
    user, error = require_user(request)
    if error:
        return error
    try:
        data = json_body(request)
        updated = update_user_profile(user, username=data.get("username"), email=data.get("email"))
        return response({"user": updated})
    except Exception as exc:
        return response({"message": str(exc)}, 400)


@csrf_exempt
@require_http_methods(["POST"])
def change_password(request):
    user, error = require_user(request)
    if error:
        return error
    try:
        data = json_body(request)
        result = change_user_password(user, data.get("current_password", ""), data.get("new_password", ""))
        return response(result)
    except Exception as exc:
        return response({"message": str(exc)}, 400)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def subjects(request):
    user, error = require_user(request)
    if error:
        return error

    if request.method == "GET":
        query = {} if user.get("role") == "admin" else {"owner_id": str(user["_id"])}
        items = [serialize(item) for item in db.subjects.find(query).sort("created_at", -1)]
        return response({"subjects": items})

    try:
        name = request.POST.get("name", "").strip()
        if not name:
            data = json_body(request)
            name = data.get("name", "").strip()
            questions = normalize_questions(data.get("questions", []))
            source_type = data.get("source_type", "json")
            source_file_name = data.get("source_file_name", "manual")
        else:
            file_obj = request.FILES.get("file")
            if not file_obj:
                raise ValueError("Файл не передан.")
            questions, source_type = parse_uploaded_questions(file_obj)
            source_file_name = file_obj.name

        questions = [generate_answers(question) for question in questions]
        if not questions:
            raise ValueError("Не удалось получить вопросы из файла.")

        subject = {
            "owner_id": str(user["_id"]),
            "name": name,
            "source_file_name": source_file_name,
            "source_type": source_type,
            "questions": questions,
            "created_at": now(),
            "updated_at": now(),
        }
        result = db.subjects.insert_one(subject)
        subject["_id"] = result.inserted_id
        audit("subject.create", user_id=str(user["_id"]), details={"subject_id": str(result.inserted_id), "questions": len(questions)}, request=request)
        return response({"subject": serialize(subject)}, 201)
    except Exception as exc:
        audit("subject.create_failed", user_id=str(user["_id"]), details={"message": str(exc)}, request=request)
        return response({"message": str(exc)}, 400)


@csrf_exempt
@require_http_methods(["GET", "PUT", "DELETE"])
def subject_detail(request, subject_id):
    user, error = require_user(request)
    if error:
        return error
    try:
        subject = db.subjects.find_one({"_id": oid(subject_id)})
    except InvalidId:
        subject = None
    if not subject or not can_access_subject(user, subject):
        return response({"message": "Блок вопросов не найден."}, 404)
    if request.method == "GET":
        return response({"subject": serialize(subject)})
    if request.method == "PUT":
        try:
            data = json_body(request)
            questions = normalize_questions(data.get("questions", []))
            if not questions:
                raise ValueError("Список вопросов не может быть пустым.")
            update = {
                "name": data.get("name", subject["name"]).strip() or subject["name"],
                "questions": questions,
                "updated_at": now(),
            }
            db.subjects.update_one({"_id": subject["_id"]}, {"$set": update})
            subject.update(update)
            audit("subject.update", user_id=str(user["_id"]), details={"subject_id": subject_id, "questions": len(questions)}, request=request)
            return response({"subject": serialize(subject)})
        except Exception as exc:
            return response({"message": str(exc)}, 400)
    db.subjects.delete_one({"_id": subject["_id"]})
    audit("subject.delete", user_id=str(user["_id"]), details={"subject_id": subject_id}, request=request)
    return response({"status": "ok"})


@csrf_exempt
@require_http_methods(["GET"])
def subject_stats(request, subject_id):
    user, error = require_user(request)
    if error:
        return error
    try:
        subject = db.subjects.find_one({"_id": oid(subject_id)})
    except InvalidId:
        subject = None
    if not subject or not can_access_subject(user, subject):
        return response({"message": "Блок вопросов не найден."}, 404)

    results_query = {"subject_id": subject_id}
    if user.get("role") != "admin":
        results_query["owner_id"] = str(user["_id"])
    results = list(db.results.find(results_query))
    attempts = len(results)
    total_correct = sum(item.get("correct_count", 0) for item in results)
    total_questions = sum(item.get("total", 0) for item in results)
    average_percent = round((total_correct / total_questions) * 100, 2) if total_questions else 0

    return response({
        "stats": {
            "subject_id": subject_id,
            "subject_name": subject["name"],
            "questions": len(subject.get("questions", [])),
            "tests": db.tests.count_documents({"subject_id": subject_id}),
            "attempts": attempts,
            "average_percent": average_percent,
        }
    })


@csrf_exempt
@require_http_methods(["POST"])
def create_test(request, subject_id):
    user, error = require_user(request)
    if error:
        return error
    try:
        subject = db.subjects.find_one({"_id": oid(subject_id)})
    except InvalidId:
        subject = None
    if not subject or not can_access_subject(user, subject):
        return response({"message": "Блок вопросов не найден."}, 404)
    questions = subject.get("questions", [])
    selected = sample(questions, min(10, len(questions)))
    prepared = []
    for question in selected:
        options = [question["correct_answer"], *question["wrong_answers"]]
        shuffle(options)
        prepared.append({**question, "options": options})
    test = {
        "owner_id": str(user["_id"]),
        "subject_id": subject_id,
        "subject_name": subject["name"],
        "questions": prepared,
        "created_at": now(),
    }
    result = db.tests.insert_one(test)
    test["_id"] = result.inserted_id
    audit("test.create", user_id=str(user["_id"]), details={"test_id": str(result.inserted_id), "subject_id": subject_id}, request=request)
    return response({"test": serialize(test)}, 201)


@csrf_exempt
@require_http_methods(["GET"])
def test_detail(request, test_id):
    user, error = require_user(request)
    if error:
        return error
    try:
        test = db.tests.find_one({"_id": oid(test_id)})
    except InvalidId:
        test = None
    if not test or not can_access_item(user, test):
        return response({"message": "Тест не найден."}, 404)
    return response({"test": serialize(test)})


@csrf_exempt
@require_http_methods(["POST"])
def submit_test(request, test_id):
    user, error = require_user(request)
    if error:
        return error
    try:
        test = db.tests.find_one({"_id": oid(test_id), "owner_id": str(user["_id"])})
    except InvalidId:
        test = None
    if not test:
        return response({"message": "Тест не найден."}, 404)

    answers = json_body(request).get("answers", {})
    correct_count = 0
    for index, question in enumerate(test["questions"]):
        if answers.get(str(index)) == question["correct_answer"]:
            correct_count += 1
    result = {
        "owner_id": str(user["_id"]),
        "test_id": test_id,
        "subject_id": test["subject_id"],
        "subject_name": test["subject_name"],
        "answers": answers,
        "correct_count": correct_count,
        "total": len(test["questions"]),
        "created_at": now(),
    }
    inserted = db.results.insert_one(result)
    result["_id"] = inserted.inserted_id
    audit("test.submit", user_id=str(user["_id"]), details={"test_id": test_id, "correct": correct_count, "total": len(test["questions"])}, request=request)
    return response({"result": serialize(result)}, 201)


@csrf_exempt
@require_http_methods(["GET"])
def results(request):
    user, error = require_user(request)
    if error:
        return error
    query = {} if user.get("role") == "admin" else {"owner_id": str(user["_id"])}
    return response({"results": [serialize(item) for item in db.results.find(query).sort("created_at", -1)]})


@csrf_exempt
@require_http_methods(["GET"])
def result_detail(request, result_id):
    user, error = require_user(request)
    if error:
        return error
    try:
        result = db.results.find_one({"_id": oid(result_id)})
    except InvalidId:
        result = None
    if not result or not can_access_item(user, result):
        return response({"message": "Результат не найден."}, 404)
    return response({"result": serialize(result)})


@csrf_exempt
@require_http_methods(["GET"])
def admin_overview(request):
    _, error = require_admin(request)
    if error:
        return error

    users_count = db.users.count_documents({})
    active_users_count = db.users.count_documents({"is_active": True})
    subjects_count = db.subjects.count_documents({})
    tests_count = db.tests.count_documents({})
    results_count = db.results.count_documents({})
    audit_count = db.audit.count_documents({})

    subjects = [serialize(item) for item in db.subjects.find().sort("created_at", -1).limit(12)]
    results = [serialize(item) for item in db.results.find().sort("created_at", -1).limit(12)]

    return response({
        "stats": {
            "users": users_count,
            "active_users": active_users_count,
            "subjects": subjects_count,
            "tests": tests_count,
            "results": results_count,
            "audit": audit_count,
        },
        "subjects": subjects,
        "results": results,
    })


@csrf_exempt
@require_http_methods(["GET"])
def admin_users(request):
    _, error = require_admin(request)
    if error:
        return error
    users = [public_user(item) for item in db.users.find().sort("created_at", -1)]
    return response({"users": users})


@csrf_exempt
@require_http_methods(["PUT"])
def admin_user_detail(request, user_id):
    admin, error = require_admin(request)
    if error:
        return error
    try:
        target = db.users.find_one({"_id": oid(user_id)})
    except InvalidId:
        target = None
    if not target:
        return response({"message": "Пользователь не найден."}, 404)

    data = json_body(request)
    update = {"updated_at": now()}

    if "role" in data:
        role = data["role"]
        if role not in ("admin", "student"):
            return response({"message": "Недопустимая роль пользователя."}, 400)
        if target.get("role") == "admin" and role != "admin":
            admins_count = db.users.count_documents({"role": "admin", "is_active": True})
            if admins_count <= 1:
                return response({"message": "Нельзя снять роль у последнего активного администратора."}, 400)
        update["role"] = role

    if "is_active" in data:
        is_active = bool(data["is_active"])
        if target.get("role") == "admin" and not is_active:
            admins_count = db.users.count_documents({"role": "admin", "is_active": True})
            if admins_count <= 1:
                return response({"message": "Нельзя отключить последнего активного администратора."}, 400)
        update["is_active"] = is_active

    db.users.update_one({"_id": target["_id"]}, {"$set": update})
    target.update(update)
    audit(
        "admin.user_update",
        user_id=str(admin["_id"]),
        details={"target_user_id": user_id, "updated": {key: value for key, value in update.items() if key != "updated_at"}},
        request=request,
    )
    return response({"user": public_user(target)})


@csrf_exempt
@require_http_methods(["GET"])
def audit_records(request):
    _, error = require_admin(request)
    if error:
        return error
    return response({"audit": list_audit()})


@csrf_exempt
@require_http_methods(["GET"])
def backup(request):
    _, error = require_admin(request)
    if error:
        return error
    data = {
        "users": [serialize(item) for item in db.users.find()],
        "subjects": [serialize(item) for item in db.subjects.find()],
        "tests": [serialize(item) for item in db.tests.find()],
        "results": [serialize(item) for item in db.results.find()],
        "audit": list_audit(1000),
        "created_at": now().isoformat(),
    }
    audit("backup.export", user_id=str(current_user(request)["_id"]), request=request)
    return response(data)
