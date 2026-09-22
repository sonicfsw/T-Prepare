import json
from pathlib import Path

from django.conf import settings


def validate_upload(file_obj):
    name = file_obj.name or ""
    extension = Path(name).suffix.lower().lstrip(".")
    if extension not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise ValueError("Недопустимый формат файла. Разрешены JSON, TXT, PDF, DOC и DOCX.")
    if file_obj.size > settings.MAX_UPLOAD_SIZE:
        raise ValueError("Файл превышает максимально допустимый размер.")
    return extension


def normalize_question(item, index):
    correct = item.get("correct_answer") or item.get("correctAnswer") or item.get("answer")
    answers = item.get("answers") or []
    if not correct and answers:
        correct = answers[0]
    wrong = item.get("wrong_answers") or item.get("wrongAnswers") or []
    if not wrong and item.get("options"):
        wrong = [option for option in item["options"] if option != correct]
    wrong = [str(answer).strip() for answer in wrong if str(answer).strip() and answer != correct]
    while len(wrong) < 3:
        wrong.append(["Нет правильного ответа", "Требуется уточнение", "Все перечисленное неверно"][len(wrong)])
    return {
        "id": item.get("id") or f"q-{index + 1}",
        "question": str(item.get("question") or item.get("title") or f"Вопрос {index + 1}").strip(),
        "correct_answer": str(correct or "").strip(),
        "wrong_answers": wrong[:3],
        "tags": item.get("tags") or [],
    }


def normalize_questions(payload):
    items = payload if isinstance(payload, list) else payload.get("questions", [])
    questions = [normalize_question(item, index) for index, item in enumerate(items)]
    return [item for item in questions if item["question"] and item["correct_answer"]]


def questions_from_text(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return normalize_questions(
        [
            {
                "question": line.lstrip("0123456789.)-: "),
                "correct_answer": "Правильный ответ нужно заполнить при редактировании.",
                "wrong_answers": ["Вариант 1", "Вариант 2", "Вариант 3"],
            }
            for line in lines
        ]
    )


def extract_text(file_obj, extension):
    if extension == "json":
        return json.loads(file_obj.read().decode("utf-8"))
    if extension == "txt":
        return file_obj.read().decode("utf-8")
    if extension == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(file_obj)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if extension == "docx":
        from docx import Document

        document = Document(file_obj)
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    if extension == "doc":
        return file_obj.read().decode("utf-8", errors="ignore")
    raise ValueError("Недопустимый формат файла.")


def parse_uploaded_questions(file_obj):
    extension = validate_upload(file_obj)
    extracted = extract_text(file_obj, extension)
    if extension == "json":
        return normalize_questions(extracted), extension
    return questions_from_text(extracted), extension
