import os
import tempfile
from pathlib import Path
from datetime import date, timedelta
from io import BytesIO
# Используется только временная SQLite, не рабочая БД.
os.environ['DATABASE_URL'] = 'sqlite:///' + str(Path(tempfile.mkdtemp()) / 'test.db')
from fastapi.testclient import TestClient
from server.main import app
from server.database import Base, engine
from server.schemas import BookCreate
from openpyxl import Workbook, load_workbook
from docx import Document
import pytest
from pydantic import ValidationError
from server.services.import_books import EXPECTED_HEADERS

@pytest.fixture
def c():
    Base.metadata.drop_all(engine)
    with TestClient(app) as client:
        yield client
B = {'title': 'Солярис', 'author': 'Лем', 'genre': 'Фантастика', 'total_copies': 2, 'isbn': 'TEST-1'}
R = {'last_name': 'Орлова', 'first_name': 'Анна', 'card_number': '001', 'registration_date': str(date.today())}

def create(c):
    b = c.post('/api/books/', json=B)
    r = c.post('/api/readers/', json=R)
    assert b.status_code == r.status_code == 201
    return (b.json()['book_id'], r.json()['reader_id'])

def loan(c, b, r, days=3):
    return c.post('/api/book-loans/', json={'book_id': b, 'reader_id': r, 'loan_date': str(date.today()), 'due_date': str(date.today() + timedelta(days=days))})

def test_book_schema():
    with pytest.raises(ValidationError):
        BookCreate(title=' ', author='a', genre='b')
    with pytest.raises(ValidationError):
        BookCreate(**B, available_copies=3)
    assert BookCreate(**B).available_copies == 2

def test_crud_search(c):
    b, r = create(c)
    assert c.get('/api/books/', params={'title': 'Солярис', 'author': 'Лем', 'genre': 'Фантастика'}).json()[0]['book_id'] == b
    assert c.get('/api/books/', params={'title': 'Несуществующая'}).json() == []
    assert c.put(f'/api/books/{b}', json={**B, 'title': 'Новое название'}).status_code == 200
    assert c.put(f'/api/readers/{r}', json={**R, 'first_name': 'Ирина'}).json()['first_name'] == 'Ирина'
    assert c.delete(f'/api/books/{b}').status_code == 204
    assert c.delete(f'/api/readers/{r}').status_code == 204
    assert c.get(f'/api/books/{b}').status_code == 404

def test_duplicate(c):
    create(c)
    assert c.post('/api/books/', json=B).status_code == 409
    assert c.post('/api/readers/', json=R).status_code == 409

def test_loan_return(c):
    b, r = create(c)
    l = loan(c, b, r).json()['loan_id']
    assert c.get(f'/api/books/{b}').json()['available_copies'] == 1
    assert c.delete(f'/api/books/{b}').status_code == 409
    assert c.delete(f'/api/readers/{r}').status_code == 409
    assert c.put(f'/api/book-loans/{l}/return').json()['status'] == 'Возвращена'
    assert c.put(f'/api/book-loans/{l}/return').status_code == 409
    assert c.get(f'/api/books/{b}').json()['available_copies'] == 2

def test_out_of_stock(c):
    b, r = create(c)
    assert loan(c, b, r).status_code == 201
    assert loan(c, b, r).status_code == 201
    assert loan(c, b, r).status_code == 409
    assert c.put(f'/api/books/{b}', json={**B, 'total_copies': 1, 'available_copies': 1}).status_code == 422

def test_dates_missing_and_delete(c):
    b, r = create(c)
    assert loan(c, b, r, -1).status_code == 422
    assert loan(c, 999, r).status_code == 404
    l = loan(c, b, r).json()['loan_id']
    assert c.delete(f'/api/book-loans/{l}').status_code == 204
    assert c.get(f'/api/books/{b}').json()['available_copies'] == 2

def test_import(c):
    w = Workbook()
    s = w.active
    s.append(EXPECTED_HEADERS)
    s.append(['Первая', 'Автор', 'Жанр', 2000, None, 'A', 2, 2])
    s.append([None, 'Автор', 'Жанр', 2001, None, 'B', 1, 1])
    s.append(['Вторая', 'Автор', 'Жанр', 2002, None, 'C', 1, 1])
    f = BytesIO()
    w.save(f)
    res = c.post('/api/import/books', files={'file': ('books.xlsx', f.getvalue())})
    assert res.status_code == 200
    assert res.json()['added'] == 2
    assert len(res.json()['errors']) == 1
    assert len(c.get('/api/books/').json()) == 2

def test_reports(c):
    b, r = create(c)
    loan(c, b, r)
    d = c.get('/api/reports/catalog')
    assert d.status_code == 200
    assert 'Солярис' in [p.text for p in Document(BytesIO(d.content)).paragraphs]
    x = c.get('/api/reports/loans', params={'start': str(date.today()), 'end': str(date.today())})
    assert x.status_code == 200
    assert load_workbook(BytesIO(x.content)).active['B2'].value == 'Солярис'
    pdf = c.get(f'/api/reports/card/{r}')
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')
    assert c.get('/api/reports/card/999').status_code == 404

def test_default_due_date(c):
    b, r = create(c)
    start = date.today() - timedelta(days=2)
    response = c.post('/api/book-loans/', json={'book_id': b, 'reader_id': r, 'loan_date': str(start)})
    assert response.status_code == 201
    assert response.json()['due_date'] == str(start + timedelta(days=14))

def test_genres(c):
    create(c)
    for i, genre in enumerate(['Роман', 'Фантастика', 'Исторический роман']):
        response = c.post('/api/books/', json={**B, 'title': f'Книга {i}', 'isbn': f'GENRE-{i}', 'genre': genre})
        assert response.status_code == 201
    genres = c.get('/api/books/genres').json()
    assert set(genres) == {'Фантастика', 'Роман', 'Исторический роман'}
    assert len(genres) == 3
    rows = c.get('/api/books/', params={'genre': 'Роман'}).json()
    assert len(rows) == 1 and rows[0]['genre'] == 'Роман'

def test_reader_form(c):
    b, r = create(c)
    other = c.post('/api/readers/', json={**R, 'card_number': '002'}).json()['reader_id']
    returned = loan(c, b, r).json()['loan_id']
    assert c.put(f'/api/book-loans/{returned}/return').status_code == 200
    past = date.today() - timedelta(days=20)
    overdue = c.post('/api/book-loans/', json={'book_id': b, 'reader_id': r, 'loan_date': str(past)}).json()['loan_id']
    assert loan(c, b, other).status_code == 201
    history = c.get('/api/book-loans/', params={'reader_id': r}).json()
    assert {row['loan_id'] for row in history} == {returned, overdue}
    for status, expected in [('Просрочена', overdue), ('Возвращена', returned)]:
        result = c.get('/api/book-loans/', params={'reader_id': r, 'status': status}).json()
        assert [row['loan_id'] for row in result] == [expected]
    assert c.get('/api/book-loans/', params={'reader_id': r, 'status': 'Активна'}).json() == []

def test_catalog_grouped_by_author(c):
    create(c)
    for title, author, isbn in [('Звёзды', 'Лем', 'G1'), ('Война и мир', 'Толстой', 'G2')]:
        assert c.post('/api/books/', json={**B, 'title': title, 'author': author, 'isbn': isbn}).status_code == 201
    response = c.get('/api/reports/catalog')
    assert response.status_code == 200
    doc = Document(BytesIO(response.content))
    paragraphs = [p.text for p in doc.paragraphs]
    headings = [p.text for p in doc.paragraphs if p.style.name == 'Heading 1']
    assert headings == ['Лем', 'Толстой']
    assert paragraphs.index('Лем') < paragraphs.index('Звёзды') < paragraphs.index('Толстой')
    assert paragraphs.index('Лем') < paragraphs.index('Солярис') < paragraphs.index('Толстой')
    assert paragraphs.index('Толстой') < paragraphs.index('Война и мир')
    assert not doc.tables
