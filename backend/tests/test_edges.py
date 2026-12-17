"""Boundary and characterization tests; no external AI or production databases."""
import json
from io import BytesIO
from zipfile import BadZipFile
from types import SimpleNamespace
from datetime import datetime, timezone, timedelta

import pytest
from bson import ObjectId
from django.core.files.uploadedfile import SimpleUploadedFile
from pypdf import PdfWriter
from pypdf.errors import PdfReadError
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from core.services import documents, generation
from core.repositories.mongo import serialize
from test_api import accounts, subject, create_test, QUESTIONS, PASSWORD


@pytest.mark.parametrize('extension', ['json', 'txt', 'doc', 'docx', 'pdf'])
@pytest.mark.parametrize('size', [3, 4, 5])
def test_extensions_and_size_boundaries(settings, extension, size):
    settings.MAX_UPLOAD_SIZE = 4
    upload = SimpleUploadedFile('FILE.' + extension.upper(), b'x' * size)
    if size > 4:
        with pytest.raises(ValueError, match='размер'):
            documents.validate_upload(upload)
    else:
        assert documents.validate_upload(upload) == extension


@pytest.mark.parametrize('extension', ['json', 'pdf', 'docx'])
@pytest.mark.parametrize('data', [b'', b'broken content'])
def test_corrupt_structured_files(extension, data):
    error = {'json': json.JSONDecodeError, 'pdf': PdfReadError, 'docx': BadZipFile}[extension]
    with pytest.raises(error):
        documents.parse_uploaded_questions(SimpleUploadedFile('file.' + extension, data))


@pytest.mark.parametrize('extension', ['txt', 'doc'])
def test_empty_text_files(extension):
    assert documents.parse_uploaded_questions(SimpleUploadedFile('empty.' + extension, b''))[0] == []


def test_real_pdf_with_text():
    writer = PdfWriter()
    page = writer.add_blank_page(300, 300)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b'BT /F1 12 Tf 20 200 Td (1. HTTP?) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(stream)
    data = BytesIO()
    writer.write(data)
    questions, kind = documents.parse_uploaded_questions(SimpleUploadedFile('text.pdf', data.getvalue()))
    assert kind == 'pdf'
    assert [q['question'] for q in questions] == ['HTTP?']


def test_normalization_items_trim_truncate_and_characterize_duplicates():
    q = {'title': ' Q ', 'answer': 'yes', 'wrong_answers': ['yes', ' a ', 'b', 'c', 'd']}
    normalized = documents.normalize_questions([q])[0]
    assert normalized['wrong_answers'] == ['a', 'b', 'c']
    assert documents.normalize_questions({'items': [q]}) == []
    # Existing implementation compares before trimming and does not deduplicate.
    q['wrong_answers'] = [' yes ', 'a', 'a']
    assert documents.normalize_questions([q])[0]['wrong_answers'] == ['yes', 'a', 'a']
    assert documents.normalize_questions([{'answer': 'yes'}])[0]['question'] == 'Вопрос 1'


def test_serializer_preserves_input_timezone():
    stamp = datetime(2024, 1, 1, tzinfo=timezone(timedelta(hours=3)))
    ident = ObjectId()
    assert serialize({'nested': [{'id': ident, 'at': stamp}]}) == {'nested': [{'id': str(ident), 'at': stamp.isoformat()}]}


def fake_ai(monkeypatch, output=None, error=None):
    import openai
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        if error:
            raise error
        return SimpleNamespace(output_text=output)
    monkeypatch.setattr(openai, 'OpenAI', lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(create=create)))
    return calls


def test_generation_without_key(settings):
    settings.OPENAI_API_KEY = ''
    question = dict(QUESTIONS[0])
    assert generation.generate_answers(question) == QUESTIONS[0]


@pytest.mark.parametrize('wrong', [['only'], ['same', 'same', 'same'], ['Нет правильного ответа']])
def test_generator_accepts_incomplete_duplicates_placeholders(settings, monkeypatch, wrong):
    settings.OPENAI_API_KEY = 'test-only'
    fake_ai(monkeypatch, json.dumps({'correct_answer': 'new', 'wrong_answers': wrong}))
    assert generation.generate_answers(dict(QUESTIONS[0]))['wrong_answers'] == wrong


def test_generation_service_error(settings, monkeypatch):
    settings.OPENAI_API_KEY = 'test-only'
    fake_ai(monkeypatch, error=RuntimeError('offline'))
    with pytest.raises(RuntimeError, match='offline'):
        generation.generate_answers(dict(QUESTIONS[0]))


def test_imported_json_is_generated_and_service_failure_is_atomic(accounts, mongo_db, settings, monkeypatch):
    api = accounts['student'][1]
    settings.OPENAI_API_KEY = 'test-only'
    calls = fake_ai(monkeypatch, json.dumps({'correct_answer': 'new', 'wrong_answers': ['a', 'b', 'c', 'd']}))
    def upload():
        return api.client.post('/api/subjects/', {'name': 'Imported', 'file': SimpleUploadedFile('q.json', json.dumps(QUESTIONS).encode())}, **api.headers)
    response = upload()
    assert response.status_code == 201
    saved = mongo_db.subjects.find_one()
    assert all(q['correct_answer'] == 'new' and q['wrong_answers'] == ['a', 'b', 'c'] for q in saved['questions'])
    assert all(q['question'] in call['input'] for q, call in zip(QUESTIONS, calls))
    fake_ai(monkeypatch, error=RuntimeError('offline'))
    assert upload().status_code == 400
    assert mongo_db.subjects.count_documents({}) == 1
    assert mongo_db.audit.find_one({'event': 'subject.create_failed'})


def test_oversize_upload_does_not_write(accounts, mongo_db, settings):
    settings.MAX_UPLOAD_SIZE = 4
    api = accounts['student'][1]
    response = api.client.post('/api/subjects/', {'name': 'Big', 'file': SimpleUploadedFile('q.txt', b'12345')}, **api.headers)
    assert response.status_code == 400
    assert mongo_db.subjects.count_documents({}) == 0
    assert mongo_db.audit.count_documents({'event': 'subject.create_failed'}) == 1


@pytest.mark.parametrize('count', [1, 9, 10, 11])
def test_sample_boundaries(accounts, mongo_db, count):
    api = accounts['student'][1]
    questions = [{**QUESTIONS[0], 'id': str(i)} for i in range(count)]
    test = create_test(api, subject(api, questions))
    assert len(test['questions']) == min(count, 10)
    assert len({q['id'] for q in test['questions']}) == min(count, 10)
    assert mongo_db.tests.find_one({'_id': ObjectId(test['_id'])})
    for q in test['questions']:
        assert set(q['options']) == {'HTTP', 'FTP', 'SMTP', 'SSH'}
        assert q['correct_answer'] == 'HTTP'  # Answer is exposed before completion.


@pytest.mark.parametrize('mode,expected', [('correct', 2), ('wrong', 0), ('mixed', 1), ('omitted', 0)])
def test_score_database(accounts, mongo_db, mode, expected):
    api = accounts['student'][1]
    test = create_test(api, subject(api))
    answers = {str(i): q['correct_answer'] if mode == 'correct' or (mode == 'mixed' and i == 0) else 'wrong' for i, q in enumerate(test['questions'])} if mode != 'omitted' else {}
    response = api.send('post', f"/tests/{test['_id']}/submit/", {'answers': answers})
    assert response.status_code == 201
    saved = mongo_db.results.find_one({'_id': ObjectId(response.json()['result']['_id'])})
    assert (saved['correct_count'], saved['total'], saved['answers']) == (expected, 2, answers)


def test_weighted_statistics_and_delete_keeps_history(accounts, mongo_db):
    api = accounts['student'][1]
    ident = subject(api)
    first = create_test(api, ident)
    api.send('post', f"/tests/{first['_id']}/submit/", {'answers': {'0': first['questions'][0]['correct_answer']}})
    questions = [{**QUESTIONS[0], 'id': str(i)} for i in range(10)]
    assert api.send('put', f'/subjects/{ident}/', {'questions': questions}).status_code == 200
    second = create_test(api, ident)
    api.send('post', f"/tests/{second['_id']}/submit/", {'answers': {str(i): 'HTTP' for i in range(9)}})
    stats = api.get(f'/subjects/{ident}/stats/').json()['stats']
    assert (stats['tests'], stats['attempts'], stats['average_percent']) == (2, 2, 83.33)
    assert api.send('delete', f'/subjects/{ident}/').status_code == 200
    assert mongo_db.subjects.count_documents({}) == 0
    assert mongo_db.tests.count_documents({'subject_id': ident}) == 2
    assert mongo_db.results.count_documents({'subject_id': ident}) == 2
    assert api.get(f"/tests/{first['_id']}/").status_code == 200


def test_admin_edits_other_block_and_accounts(accounts, mongo_db):
    user, student = accounts['student']
    admin_user, admin = accounts['admin']
    ident = subject(student)
    revised = [{**QUESTIONS[0], 'question': 'Admin edit'}]
    assert admin.send('put', f'/subjects/{ident}/', {'questions': revised}).status_code == 200
    assert mongo_db.subjects.find_one({'_id': ObjectId(ident)})['questions'][0]['question'] == 'Admin edit'
    assert admin.send('delete', f'/subjects/{ident}/').status_code == 200
    assert mongo_db.subjects.count_documents({}) == 0
    path = f"/admin/users/{user['id']}/"
    assert student.send('put', path, {'role': 'admin'}).status_code == 403
    for payload in ({'role': 'root'},):
        assert admin.send('put', path, payload).status_code == 400
        assert mongo_db.users.find_one({'_id': ObjectId(user['id'])})['role'] == 'student'
    for payload in ({'is_active': False}, {'is_active': True}, {'role': 'admin'}, {'role': 'student'}):
        assert admin.send('put', path, payload).status_code == 200
        saved = mongo_db.users.find_one({'_id': ObjectId(user['id'])})
        assert all(saved[k] == v for k, v in payload.items())
    for payload in ({'is_active': False}, {'role': 'student'}):
        assert admin.send('put', f"/admin/users/{admin_user['id']}/", payload).status_code == 400
        saved = mongo_db.users.find_one({'_id': ObjectId(admin_user['id'])})
        assert saved['is_active'] and saved['role'] == 'admin'
    backup = admin.get('/admin/backup/').json()
    assert set(backup) == {'users', 'subjects', 'tests', 'results', 'audit', 'created_at'}
    assert len(backup['users']) == mongo_db.users.count_documents({})
    assert mongo_db.audit.find_one({'event': 'backup.export'})


def test_logout_does_not_revoke_and_password_validation_is_atomic(accounts, mongo_db):
    user, api = accounts['student']
    before = mongo_db.users.find_one({'_id': ObjectId(user['id'])})
    for password in ['abc1234', 'abcdefgh', '12345678']:
        assert api.send('post', '/auth/change-password/', {'current_password': PASSWORD, 'new_password': password}).status_code == 400
        assert mongo_db.users.find_one({'_id': before['_id']})['password'] == before['password']
    assert api.send('post', '/auth/logout/').status_code == 200
    assert api.get('/auth/me/').status_code == 200
    assert mongo_db.audit.find_one({'event': 'auth.logout', 'user_id': user['id']})


def test_cli_backup_uses_isolated_database_and_reports_write_error(mongo_db, monkeypatch, tmp_path):
    from django.core.management import call_command
    from core.management.commands import backup_mongo
    monkeypatch.setattr(backup_mongo, 'db', mongo_db)
    mongo_db.users.insert_one({'email': 'test@example.com'})
    path = tmp_path / 'backup.json'
    call_command('backup_mongo', str(path))
    data = json.loads(path.read_text())
    assert set(data) == {'users', 'subjects', 'tests', 'results', 'audit'}
    assert data['users'][0]['email'] == 'test@example.com'
    assert isinstance(data['users'][0]['_id'], str)
    with pytest.raises(OSError):
        call_command('backup_mongo', str(tmp_path / 'missing' / 'backup.json'))


def test_profile_mutations_are_atomic(accounts, mongo_db):
    user, api = accounts['student']
    ident = ObjectId(user['id'])
    before = mongo_db.users.find_one({'_id': ident})
    for payload in ({'username': ' '}, {'email': 'invalid'}, {'email': 'ADMIN@example.com'}):
        assert api.send('put', '/auth/profile/', payload).status_code == 400
        assert mongo_db.users.find_one({'_id': ident}) == before
    assert api.send('put', '/auth/profile/', {'username': ' Updated ', 'email': ' UPDATED@example.com '}).status_code == 200
    saved = mongo_db.users.find_one({'_id': ident})
    assert (saved['username'], saved['email']) == ('Updated', 'updated@example.com')
    assert api.send('post', '/auth/change-password/', {'current_password': PASSWORD, 'new_password': 'Changed123'}).status_code == 200
    from django.contrib.auth.hashers import check_password
    saved = mongo_db.users.find_one({'_id': ident})
    assert check_password('Changed123', saved['password'])
    assert not check_password(PASSWORD, saved['password'])


def test_all_security_headers_and_foreign_origin(client):
    response = client.get('/api/health/', HTTP_ORIGIN='https://foreign.example')
    assert response['Referrer-Policy'] == 'same-origin'
    assert response['Permissions-Policy'] == 'geolocation=(), microphone=(), camera=()'
    assert "default-src 'self'" in response['Content-Security-Policy']
    assert 'Access-Control-Allow-Origin' not in response


@pytest.mark.django_db
def test_oauth_existing_email_and_second_user_role(accounts, client, mongo_db, django_user_model):
    from test_api import API
    person = django_user_model.objects.create_user(username='social', email=' STUDENT@example.com ')
    client.force_login(person)
    existing = API(client).get('/auth/social/session/')
    assert existing.status_code == 200
    assert existing.json()['user']['id'] == accounts['student'][0]['id']
    assert mongo_db.users.count_documents({}) == 3
    person.email = 'new-social@example.com'
    person.save()
    created = API(client).get('/auth/social/session/')
    assert created.status_code == 200
    assert created.json()['user']['role'] == 'student'
    assert mongo_db.users.count_documents({}) == 4


def test_subject_creation_reads_and_overview_match_database(accounts, mongo_db):
    user, api = accounts['student']
    ident = subject(api)
    saved = mongo_db.subjects.find_one({'_id': ObjectId(ident)})
    assert saved['owner_id'] == user['id']
    assert [q['correct_answer'] for q in saved['questions']] == ['HTTP', 'JSON']
    assert [q['wrong_answers'] for q in saved['questions']] == [q['wrong_answers'] for q in QUESTIONS]
    assert [b['_id'] for b in api.get('/subjects/').json()['subjects']] == [ident]
    before = dict(saved)
    assert api.send('put', f'/subjects/{ident}/', {'questions': []}).status_code == 400
    assert mongo_db.subjects.find_one({'_id': ObjectId(ident)}) == before
    test = create_test(api, ident)
    result = api.send('post', f"/tests/{test['_id']}/submit/", {'answers': {}}).json()['result']
    assert [r['_id'] for r in api.get('/results/').json()['results']] == [result['_id']]
    admin = accounts['admin'][1]
    assert admin.get(f"/results/{result['_id']}/").status_code == 200
    stats = admin.get('/admin/overview/').json()['stats']
    for key in ('users', 'subjects', 'tests', 'results', 'audit'):
        assert stats[key] == mongo_db[key].count_documents({})
    assert stats['active_users'] == 3


@pytest.mark.parametrize('path,method', [('/subjects/bad/tests/', 'post'), ('/tests/bad/submit/', 'post'), ('/admin/users/bad/', 'put')])
def test_mutating_invalid_ids_do_not_write(accounts, mongo_db, path, method):
    before = {name: mongo_db[name].count_documents({}) for name in ('users', 'subjects', 'tests', 'results')}
    assert accounts['admin'][1].send(method, path).status_code == 404
    assert before == {name: mongo_db[name].count_documents({}) for name in before}


@pytest.mark.parametrize('payload', [
    {'username': ' ', 'email': 'test@example.com', 'password': 'abcd1234'},
    {'username': 'Test', 'email': 'invalid', 'password': 'abcd1234'},
    {'username': 'Test', 'email': 'test@example.com', 'password': 'abc1234'},
    {'username': 'Test', 'email': 'test@example.com', 'password': 'abcdefgh'},
    {'username': 'Test', 'email': 'test@example.com', 'password': '12345678'},
])
def test_registration_http_validation_never_writes(client, mongo_db, payload):
    from test_api import API
    assert API(client).send('post', '/auth/register/', payload).status_code == 400
    assert mongo_db.users.count_documents({}) == 0


def test_multipart_persists_original_answers(accounts, mongo_db):
    api = accounts['student'][1]
    response = api.client.post('/api/subjects/', {'name': 'Original', 'file': SimpleUploadedFile('q.json', json.dumps(QUESTIONS).encode())}, **api.headers)
    assert response.status_code == 201
    saved = mongo_db.subjects.find_one({'_id': ObjectId(response.json()['subject']['_id'])})
    assert len(saved['questions']) == 2
    for original, actual in zip(QUESTIONS, saved['questions']):
        assert all(actual[k] == v for k, v in original.items())
    assert mongo_db.audit.find_one({'event': 'subject.create', 'details.subject_id': str(saved['_id'])})


def test_zero_stats_and_admin_creates_own_test_on_foreign_block(accounts, mongo_db):
    student = accounts['student'][1]
    admin_user, admin = accounts['admin']
    ident = subject(student)
    stats = student.get(f'/subjects/{ident}/stats/').json()['stats']
    assert (stats['tests'], stats['attempts'], stats['average_percent']) == (0, 0, 0)
    test = create_test(admin, ident)
    assert test['owner_id'] == admin_user['id']
    assert mongo_db.tests.find_one({'_id': ObjectId(test['_id'])})['owner_id'] == admin_user['id']
    assert student.get(f"/tests/{test['_id']}/").status_code == 404
