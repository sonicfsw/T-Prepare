import json
from io import BytesIO
from types import SimpleNamespace

import pytest
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from docx import Document
from pypdf import PdfWriter

from core.repositories import mongo
from core.services import auth, documents, generation


@pytest.mark.parametrize("password", ["abc1234", "abcdefgh", "12345678"])
def test_password_rejects_short_and_single_character_classes(password):
    with pytest.raises(ValueError):
        auth.validate_password(password)


def test_password_accepts_exactly_eight_characters():
    auth.validate_password("abcd1234")


@pytest.mark.parametrize("username,email", [("  ", "a@example.com"), ("Name", "invalid")])
def test_invalid_identity_never_creates_account(mongo_db, username, email):
    with pytest.raises(ValueError):
        auth.register_user(username, email, "abcd1234")
    assert mongo_db.users.count_documents({}) == 0


def test_token_valid_expired_malformed_and_disabled(mongo_db, monkeypatch):
    monkeypatch.setattr(signing.time, "time", lambda: 2_000_000_000)
    user = auth.register_user("Test", "test@example.com", "abcd1234")
    token = auth.login_user("test@example.com", "abcd1234")["token"]
    assert str(auth.user_from_token(token)["_id"]) == user["id"]
    for payload in ({}, {"user_id": "invalid"}):
        assert auth.user_from_token(signing.dumps(payload, salt=auth.TOKEN_SALT)) is None
    assert auth.user_from_token("") is None
    assert auth.user_from_token("bad token") is None
    monkeypatch.setattr(signing.time, "time", lambda: 2_000_086_401)
    assert auth.user_from_token(token) is None
    monkeypatch.setattr(signing.time, "time", lambda: 2_000_000_000)
    mongo_db.users.update_one({"_id": mongo.oid(user["id"])}, {"$set": {"is_active": False}})
    assert auth.user_from_token(token) is None


def test_serialization_handles_nested_identifiers_and_utc_dates():
    ident = mongo.oid("507f1f77bcf86cd799439011")
    timestamp = mongo.now()
    assert mongo.serialize({"items": [ident, timestamp, 3]}) == {
        "items": [str(ident), timestamp.isoformat(), 3]
    }
    assert timestamp.utcoffset().total_seconds() == 0


@pytest.mark.parametrize("payload", [
    [{"title": " DNS? ", "answers": ["Name resolution"], "options": ["Name resolution", "Other", " "]}],
    {"questions": [{"question": " DNS? ", "correctAnswer": "Name resolution", "wrongAnswers": ["Other"]}]},
])
def test_question_aliases_and_option_padding(payload):
    question, = documents.normalize_questions(payload)
    assert question["id"] == "q-1"
    assert question["question"] == "DNS?"
    assert question["correct_answer"] == "Name resolution"
    assert question["wrong_answers"][0] == "Other"
    assert len(question["wrong_answers"]) == 3
    assert "Name resolution" not in question["wrong_answers"]


def test_blank_questions_and_missing_answers_are_removed():
    assert documents.normalize_questions([
        {"question": "   ", "answer": "yes"}, {"question": "Missing answer"}
    ]) == []


def test_upload_validation_checks_inclusive_limit_and_extension(settings):
    settings.MAX_UPLOAD_SIZE = 4
    assert documents.validate_upload(SimpleUploadedFile("TEST.TXT", b"1234")) == "txt"
    with pytest.raises(ValueError, match="размер"):
        documents.validate_upload(SimpleUploadedFile("test.txt", b"12345"))
    with pytest.raises(ValueError, match="формат"):
        documents.validate_upload(SimpleUploadedFile("test.exe", b"1234"))


@pytest.mark.parametrize("extension,data,expected", [
    ("txt", b"1. DNS?\n\n2) HTTP?", ["DNS?", "HTTP?"]),
    ("doc", b"1. HTTP?\xff", ["HTTP?"]),
])
def test_text_import_splits_questions_and_strips_numbering(extension, data, expected):
    questions, kind = documents.parse_uploaded_questions(SimpleUploadedFile(f"test.{extension}", data))
    assert kind == extension
    assert [q["question"] for q in questions] == expected


def test_docx_import_uses_real_document():
    doc = Document()
    doc.add_paragraph("1. HTTP?")
    doc.add_paragraph("2. DNS?")
    data = BytesIO()
    doc.save(data)
    questions, kind = documents.parse_uploaded_questions(SimpleUploadedFile("test.docx", data.getvalue()))
    assert kind == "docx"
    assert [q["question"] for q in questions] == ["HTTP?", "DNS?"]


def test_blank_pdf_yields_no_questions():
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    data = BytesIO()
    writer.write(data)
    assert documents.parse_uploaded_questions(SimpleUploadedFile("blank.pdf", data.getvalue())) == ([], "pdf")
    with pytest.raises(ValueError, match="формат"):
        documents.extract_text(BytesIO(), "exe")


@pytest.mark.parametrize("output,expected", [
    ("not JSON", "old"),
    (json.dumps({"correct_answer": "new", "wrong_answers": ["a", "b", "c", "d"]}), "new"),
    ("{}", "old"),
])
def test_openai_adapter_parses_response_or_preserves_original(settings, monkeypatch, output, expected):
    import openai

    settings.OPENAI_API_KEY = "test-key"
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(output_text=output)

    monkeypatch.setattr(openai, "OpenAI", lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(create=create)))
    question = {"question": "HTTP?", "correct_answer": "old", "wrong_answers": ["x", "y", "z"]}
    result = generation.generate_answers(question)
    assert result["correct_answer"] == expected
    assert result["wrong_answers"] == (["a", "b", "c"] if expected == "new" else ["x", "y", "z"])
    assert len(calls) == 1
    assert "HTTP?" in calls[0]["input"]
