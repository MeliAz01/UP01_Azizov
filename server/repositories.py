from sqlalchemy import select
from .models import Book, Reader, BookLoan


class BookRepository:

    @staticmethod
    def list(db):
        return db.scalars(select(Book).order_by(Book.title)).all()


class ReaderRepository:

    @staticmethod
    def get(db, reader_id):
        return db.get(Reader, reader_id)


class IssueRepository:

    @staticmethod
    def period(db, start, end):
        return db.scalars(select(BookLoan).where(BookLoan.loan_date.between(start,end)).order_by(BookLoan.loan_date)).all()
