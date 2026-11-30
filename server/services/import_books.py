from openpyxl import load_workbook
from sqlalchemy import select
from ..models import Book
from ..schemas import BookCreate

EXPECTED_HEADERS = [
    'title',
    'author',
    'genre',
    'publication_year',
    'publisher',
    'isbn',
    'total_copies',
    'available_copies',
]


def import_books_xlsx(file_path, db):
    wb = load_workbook(file_path, read_only=True, data_only=True)
    try:
        rows = wb.active.iter_rows(values_only=True)
        headers = list(next(rows, ()))
        if headers[:8] != EXPECTED_HEADERS:
            raise ValueError('Неверные заголовки XLSX')

        added, errors = 0, []
        for row_no, row in enumerate(rows, 2):
            if all(v is None for v in row):
                continue
            try:
                data = dict(zip(EXPECTED_HEADERS, row))
                for field in ('title', 'author', 'genre', 'publisher', 'isbn'):
                    if data.get(field) is not None:
                        data[field] = str(data[field])
                if data.get('total_copies') is None:
                    data['total_copies'] = 1

                book = BookCreate(**data)
                if book.available_copies != book.total_copies:
                    raise ValueError('Новые экземпляры должны быть доступны')

                # SAVEPOINT: ошибка одной строки не отменяет предыдущие вставки.
                with db.begin_nested():
                    if book.isbn and db.scalar(select(Book).where(Book.isbn == book.isbn)):
                        raise ValueError('ISBN уже существует')
                    db.add(Book(**book.model_dump()))
                    db.flush()
                added += 1
            except Exception as exc:
                errors.append(f'Строка {row_no}: {str(exc)[:240]}')

        db.commit()
        return {'added': added, 'errors': errors}
    finally:
        wb.close()
