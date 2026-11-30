from datetime import date, timedelta
from pydantic import BaseModel, ConfigDict, Field, model_validator

class BookBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=150)
    genre: str = Field(min_length=1, max_length=100)
    publication_year: int | None = Field(default=None, ge=1, le=9999)
    publisher: str | None = Field(default=None, max_length=150)
    isbn: str | None = Field(default=None, max_length=20)
    total_copies: int = Field(default=1, ge=0)
    available_copies: int | None = Field(default=None, ge=0)

    @model_validator(mode='after')
    def validate_counts(self):
        if self.available_copies is None:
            self.available_copies = self.total_copies
        if self.available_copies > self.total_copies:
            raise ValueError('Доступно больше, чем всего')
        if not self.isbn:
            self.isbn = None
        return self

class BookCreate(BookBase):
    pass

class BookUpdate(BookBase):
    pass

class BookOut(BookBase):
    book_id: int
    model_config = ConfigDict(from_attributes=True)

class ReaderBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    last_name: str = Field(min_length=1, max_length=60)
    first_name: str = Field(min_length=1, max_length=60)
    middle_name: str | None = Field(default=None, max_length=60)
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=120)
    card_number: str = Field(min_length=1, max_length=20)
    registration_date: date

class ReaderCreate(ReaderBase):
    pass

class ReaderUpdate(ReaderBase):
    pass

class ReaderOut(ReaderBase):
    reader_id: int
    model_config = ConfigDict(from_attributes=True)

class LoanCreate(BaseModel):
    book_id: int
    reader_id: int
    loan_date: date
    due_date: date | None = None

    @model_validator(mode='after')
    def default_due_date(self):
        # Если срок не передан, автоматически прибавляем 14 дней.
        if self.due_date is None:
            self.due_date = self.loan_date + timedelta(days=14)
        return self

class LoanOut(BaseModel):
    loan_id: int
    book_id: int
    reader_id: int
    loan_date: date
    due_date: date
    return_date: date | None
    status: str
    model_config = ConfigDict(from_attributes=True)
