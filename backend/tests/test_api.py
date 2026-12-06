import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

PASSWORD = "Testpass123"
QUESTIONS = [
    {"question": "Какой протокол?", "correct_answer": "HTTP", "wrong_answers": ["FTP", "SMTP", "SSH"]},
    {"question": "Какой формат?", "correct_answer": "JSON", "wrong_answers": ["PNG", "MP3", "EXE"]},
]


class API:
    def __init__(self, client, token=None):
        self.client = client
        self.headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}

    def get(self, path):
        return self.client.get("/api" + path, **self.headers)

    def send(self, method, path, payload=None):
        return getattr(self.client, method)(
            "/api" + path, json.dumps(payload or {}), content_type="application/json", **self.headers
        )


def register(client, email, name="Student"):
    response = API(client).send("post", "/auth/register/", {
        "username": name, "email": email, "password": PASSWORD
    })
    assert response.status_code == 201, response.content
    return response.json()["user"]


def login(client, email, password=PASSWORD):
    return API(client).send("post", "/auth/login/", {"email": email, "password": password})


@pytest.fixture
def accounts(client, mongo_db):
    result = {}
    for name in ("admin", "student", "other"):
        email = f"{name}@example.com"
        user = register(client, email)
        response = login(client, email)
        assert response.status_code == 200
        result[name] = (user, API(client, response.json()["token"]))
    return result


def subject(api, questions=QUESTIONS):
    response = api.send("post", "/subjects/", {"name": "Network", "questions": questions})
    assert response.status_code == 201, response.content
    return response.json()["subject"]["_id"]


def create_test(api, subject_id):
    response = api.send("post", f"/subjects/{subject_id}/tests/")
    assert response.status_code == 201, response.content
    return response.json()["test"]


def test_registration_login_duplicate_and_audit(client, mongo_db):
    admin = register(client, " ADMIN@Example.com ", " Admin ")
    student = register(client, "student@example.com")
    assert (admin["role"], student["role"]) == ("admin", "student")
    assert (admin["username"], admin["email"]) == ("Admin", "admin@example.com")
    assert "password" not in admin
    assert mongo_db.users.find_one({"email": admin["email"]})["password"] != PASSWORD
    duplicate = API(client).send("post", "/auth/register/", {
        "username": "Other", "email": "ADMIN@example.com", "password": PASSWORD
    })
    assert duplicate.status_code == 400
    assert mongo_db.users.count_documents({}) == 2
    assert login(client, "admin@example.com", "Wrongpass123").status_code == 401
    token = login(client, " ADMIN@example.com ").json()["token"]
    api = API(client, token)
    assert api.get("/auth/me/").json()["user"]["id"] == admin["id"]
    assert api.send("post", "/auth/logout/").status_code == 200
    assert mongo_db.audit.find_one({"event": "auth.logout", "user_id": admin["id"]})


def test_profile_validation_and_password_change(accounts, client):
    _, api = accounts["student"]
    for payload in ({"username": ""}, {"email": "invalid"}, {"email": "admin@example.com"}):
        assert api.send("put", "/auth/profile/", payload).status_code == 400
    updated = api.send("put", "/auth/profile/", {"username": " New ", "email": " NEW@Example.com "})
    assert updated.status_code == 200
    assert updated.json()["user"]["email"] == "new@example.com"
    assert api.get("/auth/me/").json()["user"]["username"] == "New"
    assert api.send("post", "/auth/change-password/", {
        "current_password": "incorrect", "new_password": "Newpass123"
    }).status_code == 400
    assert api.send("post", "/auth/change-password/", {
        "current_password": PASSWORD, "new_password": "Newpass123"
    }).status_code == 200
    assert login(client, "new@example.com").status_code == 401
    assert login(client, "new@example.com", "Newpass123").status_code == 200


@pytest.mark.django_db
def test_oauth_session_bridge_without_external_provider(client, mongo_db, django_user_model):
    assert API(client).get("/auth/social/session/").status_code == 401
    person = django_user_model.objects.create_user(username="oauth", email=" OAuth@Example.com ")
    client.force_login(person)
    created = API(client).get("/auth/social/session/")
    assert created.status_code == 200, created.content
    user = created.json()["user"]
    assert user["email"] == "oauth@example.com"
    assert user["role"] == "admin"
    assert API(client).get("/auth/social/session/").json()["user"]["id"] == user["id"]
    mongo_db.users.update_one({"email": user["email"]}, {"$set": {"is_active": False}})
    assert API(client).get("/auth/social/session/").status_code == 400
    person.email = ""
    person.save()
    assert API(client).get("/auth/social/session/").status_code == 400
    assert mongo_db.users.count_documents({}) == 1


def test_upload_update_delete_and_isolation(accounts):
    user, student = accounts["student"]
    _, other = accounts["other"]
    _, admin = accounts["admin"]
    uploaded = student.client.post("/api/subjects/", {
        "name": "  Network  ",
        "file": SimpleUploadedFile("questions.json", json.dumps(QUESTIONS).encode(), "application/json")
    }, **student.headers)
    assert uploaded.status_code == 201, uploaded.content
    block = uploaded.json()["subject"]
    path = f"/subjects/{block['_id']}/"
    assert block["owner_id"] == user["id"]
    assert block["name"] == "Network"
    assert block["questions"][0]["correct_answer"] == "HTTP"
    assert other.get(path).status_code == 404
    assert other.send("put", path, {"questions": QUESTIONS}).status_code == 404
    assert other.send("delete", path).status_code == 404
    assert other.get("/subjects/").json()["subjects"] == []
    assert admin.get(path).status_code == 200
    assert len(admin.get("/subjects/").json()["subjects"]) == 1
    assert student.send("put", path, {"questions": []}).status_code == 400
    revised = [{**QUESTIONS[0], "question": "Новый текст"}, QUESTIONS[1]]
    assert student.send("put", path, {"questions": revised}).status_code == 200
    reread = student.get(path).json()["subject"]
    assert reread["questions"][0]["question"] == "Новый текст"
    assert reread["questions"][0]["wrong_answers"] == QUESTIONS[0]["wrong_answers"]
    assert reread["questions"][0]["correct_answer"] == "HTTP"
    assert student.send("delete", path).status_code == 200
    assert student.get(path).status_code == 404


def test_invalid_uploads_leave_no_blocks_and_write_audit(accounts, mongo_db):
    _, api = accounts["student"]
    assert api.send("post", "/subjects/", {"name": "Empty", "questions": []}).status_code == 400
    for data in [
        {"name": "No file"},
        {"name": "Bad", "file": SimpleUploadedFile("bad.json", b"{")},
        {"name": "Bad", "file": SimpleUploadedFile("bad.exe", b"x")},
    ]:
        assert api.client.post("/api/subjects/", data, **api.headers).status_code == 400
    assert mongo_db.subjects.count_documents({}) == 0
    assert mongo_db.audit.count_documents({"event": "subject.create_failed"}) == 4


def test_scoring_stats_persistence_and_ownership(accounts):
    _, api = accounts["student"]
    _, other = accounts["other"]
    _, admin = accounts["admin"]
    ident = subject(api)
    path = f"/subjects/{ident}/"
    assert api.get(path + "stats/").json()["stats"]["average_percent"] == 0
    assert other.get(path + "stats/").status_code == 404
    assert other.send("post", path + "tests/").status_code == 404
    test = create_test(api, ident)
    test_path = f"/tests/{test['_id']}/"
    assert api.get(test_path).status_code == 200
    assert admin.get(test_path).status_code == 200
    assert other.get(test_path).status_code == 404
    for forbidden in (other, admin):
        assert forbidden.send("post", test_path + "submit/", {"answers": {}}).status_code == 404
    answers = {str(i): "HTTP" if q["correct_answer"] == "HTTP" else "PNG"
               for i, q in enumerate(test["questions"])}
    response = api.send("post", test_path + "submit/", {"answers": answers})
    assert response.status_code == 201
    result = response.json()["result"]
    assert (result["correct_count"], result["total"]) == (1, 2)
    assert result["answers"] == answers
    result_path = f"/results/{result['_id']}/"
    assert api.get(result_path).json()["result"]["correct_count"] == 1
    assert other.get(result_path).status_code == 404
    assert other.get("/results/").json()["results"] == []
    assert len(admin.get("/results/").json()["results"]) == 1
    assert api.get(path + "stats/").json()["stats"]["average_percent"] == 50
    omitted = api.send("post", test_path + "submit/", {"answers": {}})
    assert omitted.json()["result"]["correct_count"] == 0
    stats = api.get(path + "stats/").json()["stats"]
    assert (stats["attempts"], stats["tests"], stats["average_percent"]) == (2, 1, 25)


def test_test_generation_caps_sample_and_preserves_options(accounts):
    _, api = accounts["student"]
    questions = [{**QUESTIONS[0], "id": str(i), "question": f"Question {i}"} for i in range(11)]
    test = create_test(api, subject(api, questions))
    assert len({q["id"] for q in test["questions"]}) == 10
    for q in test["questions"]:
        assert sorted(q["options"]) == sorted(["HTTP", "FTP", "SMTP", "SSH"])


def test_admin_permissions_last_admin_and_backup(accounts, client):
    admin_user, admin = accounts["admin"]
    user, student = accounts["student"]
    for path in ("/admin/overview/", "/admin/users/", "/audit/", "/admin/backup/"):
        assert student.get(path).status_code == 403
    admin_path = f"/admin/users/{admin_user['id']}/"
    for payload in ({"role": "student"}, {"is_active": False}, {"role": "root"}):
        assert admin.send("put", admin_path, payload).status_code == 400
    user_path = f"/admin/users/{user['id']}/"
    assert admin.send("put", user_path, {"is_active": False}).status_code == 200
    assert login(client, user["email"]).status_code == 401
    assert student.get("/auth/me/").status_code == 401
    users = admin.get("/admin/users/").json()["users"]
    assert len(users) == 3
    assert all("password" not in u for u in users)
    assert admin.get("/admin/overview/").json()["stats"]["active_users"] == 2
    assert admin.get("/admin/backup/").status_code == 200
    assert len(admin.get("/admin/backup/").json()["users"]) == 3
    assert any(a["event"] == "backup.export" for a in admin.get("/audit/").json()["audit"])


@pytest.mark.parametrize("path", [
    "/auth/me/", "/subjects/", "/results/", "/admin/overview/", "/audit/", "/admin/backup/"
])
def test_protected_routes_require_session(client, mongo_db, path):
    assert API(client).get(path).status_code == 401


@pytest.mark.parametrize("path", ["/subjects/bad/", "/subjects/bad/stats/", "/tests/bad/", "/results/bad/"])
def test_malformed_identifiers_are_not_found(accounts, path):
    assert accounts["student"][1].get(path).status_code == 404


def test_health_and_cors_preflight(client):
    response = client.get("/api/health/", HTTP_ORIGIN="http://localhost:5173")
    assert response.json() == {"status": "ok"}
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Access-Control-Allow-Origin"] == "http://localhost:5173"
    allowed = client.options("/api/subjects/", HTTP_ORIGIN="http://localhost:5173")
    assert allowed.status_code == 200
    assert "Authorization" in allowed["Access-Control-Allow-Headers"]
    blocked = client.options("/api/subjects/", HTTP_ORIGIN="https://not-allowed.example")
    assert "Access-Control-Allow-Origin" not in blocked
