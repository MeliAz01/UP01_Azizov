"""Проверка интерфейса в Chromium с изолированной тестовой базой."""

import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

# Не подключаемся к рабочей базе и не меняем данные пользователя.
temp = tempfile.TemporaryDirectory()
os.environ['DATABASE_URL'] = 'sqlite:///' + str(Path(temp.name) / 'browser.db')

from fastapi.testclient import TestClient
from server.main import app

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / 'screenshots'


def test_interface(client, page):
    """Проверяем реальные HTML, CSS и JS через тестовый сервер FastAPI."""
    def request(source, url, options):
        response = client.request(
            options.get('method', 'GET'),
            url,
            content=options.get('body'),
            headers=options.get('headers', {}),
        )
        return {
            'status': response.status_code,
            'data': response.json() if response.content else None,
        }

    page.expose_binding('backendRequest', request)
    html = (ROOT / 'client/index.html').read_text(encoding='utf-8')
    css = (ROOT / 'client/style.css').read_text(encoding='utf-8')
    js = (ROOT / 'client/app.js').read_text(encoding='utf-8')
    bridge = '''<script>
        window.fetch = async (url, options = {}) => {
            const r = await window.backendRequest(url, options);
            return {ok: r.status >= 200 && r.status < 300,
                status: r.status, json: async () => r.data};
        };
    </script>'''
    html = html.replace('<link rel="stylesheet" href="/static/style.css">', f'<style>{css}</style>')
    html = html.replace('<script src="/static/app.js"></script>', bridge + f'<script>{js}</script>')
    page.set_content(html)
    page.get_by_text('Работа с каталогом').wait_for()
    page.screenshot(path=SCREENSHOTS / 'desktop_home.png')

    page.get_by_role('button', name='Книги', exact=True).click()
    page.locator('#genreFilter option').last.wait_for(state='attached')
    page.get_by_text('Солярис', exact=True).wait_for()
    options = page.locator('#genreFilter option').all_text_contents()
    assert set(options) == {'Все жанры', 'Фантастика', 'Роман'}
    page.locator('#genreFilter').select_option('Роман')
    page.get_by_text('Война и мир', exact=True).wait_for()
    page.get_by_text('Солярис', exact=True).wait_for(state='hidden')
    page.screenshot(path=SCREENSHOTS / 'desktop_books.png')

    page.get_by_role('button', name='Выдачи', exact=True).click()
    page.locator('.record.overdue').wait_for()
    assert page.locator('.record.overdue .status-overdue').inner_text() == 'Просрочена'
    assert page.locator('.record.overdue').evaluate('(e) => getComputedStyle(e).backgroundColor') == 'rgb(255, 241, 241)'
    page.screenshot(path=SCREENSHOTS / 'desktop_loans.png')
    page.get_by_role('button', name='Оформить выдачу').click()
    assert page.locator('[name=due_date]').input_value() == str(date.today() + timedelta(days=14))
    new_date = date.today() - timedelta(days=1)
    page.locator('[name=loan_date]').fill(str(new_date))
    page.locator('[name=loan_date]').dispatch_event('change')
    assert page.locator('[name=due_date]').input_value() == str(new_date + timedelta(days=14))
    page.screenshot(path=SCREENSHOTS / 'desktop_loan_form.png')
    page.get_by_role('button', name='Отмена').click()

    page.get_by_role('button', name='Читатели', exact=True).click()
    page.get_by_role('button', name='Формуляр читателя').first.click()
    page.locator('.reader-table tbody tr').first.wait_for()
    assert page.locator('.reader-table tbody tr').count() == 3
    assert page.locator('.reader-table .overdue').count() == 1
    page.screenshot(path=SCREENSHOTS / 'desktop_reader_form.png')
    page.locator('#readerFilter select').select_option('Просрочена')
    page.get_by_text('Записей: 1', exact=True).wait_for()
    assert page.locator('.reader-table tbody tr').count() == 1
    assert page.locator('.reader-table .overdue').count() == 1
    page.get_by_role('button', name='Закрыть').click()

    page.get_by_role('button', name='Отчёты', exact=True).click()
    page.get_by_text('Скачать DOCX').wait_for()
    page.screenshot(path=SCREENSHOTS / 'desktop_reports.png')
    page.get_by_role('button', name='Импорт', exact=True).click()
    page.get_by_text('Загрузка списка книг').wait_for()
    page.screenshot(path=SCREENSHOTS / 'desktop_import.png')


def main():
    SCREENSHOTS.mkdir(exist_ok=True)
    with TestClient(app) as client, sync_playwright() as playwright:
        books = [
            ('Солярис', 'Лем Станислав', 'Фантастика'),
            ('Непобедимый', 'Лем Станислав', 'Фантастика'),
            ('Война и мир', 'Толстой Лев', 'Роман'),
        ]
        ids = []
        for title, author, genre in books:
            response = client.post('/api/books/', json={
                'title': title, 'author': author, 'genre': genre, 'total_copies': 3,
            })
            response.raise_for_status()
            ids.append(response.json()['book_id'])
        response = client.post('/api/readers/', json={
            'last_name': 'Орлова', 'first_name': 'Анна', 'card_number': '001',
            'registration_date': str(date.today()),
        })
        response.raise_for_status()
        reader_id = response.json()['reader_id']
        for index, days in enumerate([20, 0, 3]):
            response = client.post('/api/book-loans/', json={
                'book_id': ids[index], 'reader_id': reader_id,
                'loan_date': str(date.today() - timedelta(days=days)),
            })
            response.raise_for_status()
            if index == 2:
                client.put(f"/api/book-loans/{response.json()['loan_id']}/return").raise_for_status()

        executable = os.getenv('CHROMIUM_PATH')
        if not executable and Path('/usr/bin/chromium').exists():
            executable = '/usr/bin/chromium'
        browser = playwright.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1280, 'height': 800})
        test_interface(client, page)
        browser.close()

        # Актуальные примеры документов с демонстрационными данными.
        for name, url in [
            ('catalog.docx', '/api/reports/catalog'),
            ('loans.xlsx', '/api/reports/loans?start=2000-01-01&end=2099-12-31'),
            ('reader_card.pdf', f'/api/reports/card/{reader_id}'),
        ]:
            response = client.get(url)
            response.raise_for_status()
            (ROOT / 'reports' / name).write_bytes(response.content)
    print('Проверка Chromium: дата +14 дней, список жанров, формуляр, красная подсветка — успешно.')


if __name__ == '__main__':
    main()
