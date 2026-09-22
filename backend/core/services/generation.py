import json

from django.conf import settings


def generate_answers(question):
    if not settings.OPENAI_API_KEY: 
        return question

    from openai import OpenAI

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    prompt = (
        "Сгенерируй JSON для тестового вопроса на русском языке. "
        "Нужны поля correct_answer и wrong_answers из трех правдоподобных вариантов. "
        f"Вопрос: {question['question']}"
    )
    response = client.responses.create(
        model=settings.OPENAI_MODEL,
        input=prompt,
    )
    try:
        data = json.loads(response.output_text)
    except json.JSONDecodeError:
        return question

    question["correct_answer"] = data.get("correct_answer") or question["correct_answer"]
    question["wrong_answers"] = (data.get("wrong_answers") or question["wrong_answers"])[:3]
    return question
