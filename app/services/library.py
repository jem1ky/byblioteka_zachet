from pathlib import Path
from threading import RLock

from app.models.book import Book


class LibraryService:
    def __init__(self, storage_path: Path, delimiter: str) -> None:
        self.storage_path = Path(storage_path)
        self.delimiter = delimiter
        self.books: list[Book] = []
        self._lock = RLock()
        self.load_books()

    def add_book(self, title: str, author: str, year: int) -> Book:
        with self._lock:
            book = Book(title=title, author=author, year=year)
            self.books.append(book)
            return book

    def get_all_books(self) -> list[Book]:
        with self._lock:
            return list(self.books)

    def search_books(self, query: str) -> list[Book]:
        normalized_query = query.strip().lower()
        if not normalized_query:
            return []

        with self._lock:
            return [
                book
                for book in self.books
                if normalized_query in book.title.lower()
                or normalized_query in book.author.lower()
            ]

    def load_books(self) -> None:
        with self._lock:
            self.books = []
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)

            if not self.storage_path.exists():
                self.storage_path.touch(encoding="utf-8")
                return

            with self.storage_path.open("r", encoding="utf-8") as file:
                for line in file:
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        self.books.append(Book.from_line(stripped, self.delimiter))
                    except ValueError:
                        continue

    def save_books(self) -> None:
        with self._lock:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            with self.storage_path.open("w", encoding="utf-8") as file:
                for book in self.books:
                    file.write(book.to_line(self.delimiter) + "\n")
