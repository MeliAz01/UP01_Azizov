from datetime import date, timedelta
from server.database import Base, engine, SessionLocal
from server.models import Book, Reader, BookLoan
from server.services.import_books import import_books_xlsx

Base.metadata.create_all(engine)

with SessionLocal() as db:
    if db.query(Book).count() or db.query(Reader).count() or db.query(BookLoan).count():
        raise SystemExit('Заполнение предназначено только для пустой БД')

    import_books_xlsx('imports/books.xlsx', db)

    r = Reader(
        last_name='Орлова',
        first_name='Анна',
        middle_name='Игоревна',
        card_number='Д-001',
        phone='000-000-00-00',
        registration_date=date.today(),
    )
    db.add(r)
    db.flush()

    b = db.query(Book).filter_by(title='Солярис').one()
    b.available_copies -= 1

    db.add(
        BookLoan(
            book_id=b.book_id,
            reader_id=r.reader_id,
            loan_date=date.today(),
            due_date=date.today() + timedelta(days=14),
            status='Активна',
        )
    )
    db.commit()
