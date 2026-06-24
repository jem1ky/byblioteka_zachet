from pathlib import Path


FILES = {
    ".gitignore": """__pycache__/
*.pyc
""",
    "app/config/settings.py": """from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
BOOKS_FILE = DATA_DIR / "books.txt"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"
DELIMITER = ";"
APP_TITLE = "Library Flow"
HOST = "127.0.0.1"
PORT = 8081
""",
    "app/models/book.py": """from dataclasses import dataclass


@dataclass
class Book:
    title: str
    author: str
    year: int

    def to_line(self, delimiter: str) -> str:
        safe_title = self.title.replace(delimiter, ",")
        safe_author = self.author.replace(delimiter, ",")
        return delimiter.join((safe_title, safe_author, str(self.year)))

    @classmethod
    def from_line(cls, line: str, delimiter: str) -> "Book":
        parts = line.strip().split(delimiter)
        if len(parts) != 3:
            raise ValueError("Некорректный формат строки книги.")
        title, author, year_text = parts
        return cls(title=title, author=author, year=int(year_text))

    def to_dict(self) -> dict[str, str | int]:
        return {
            "title": self.title,
            "author": self.author,
            "year": self.year,
        }
""",
    "app/services/library.py": """from pathlib import Path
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
                    file.write(book.to_line(self.delimiter) + "\\n")
""",
    "app/utils/helpers.py": """from datetime import datetime


def validate_non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"Поле '{field_name}' не должно быть пустым.")
    return cleaned


def validate_year(year_text: str) -> int:
    cleaned = year_text.strip()
    if not cleaned.isdigit():
        raise ValueError("Год издания должен быть целым положительным числом.")

    year = int(cleaned)
    current_year = datetime.now().year
    if year < 1 or year > current_year:
        raise ValueError(f"Год издания должен быть в диапазоне от 1 до {current_year}.")
    return year
""",
    "app/routes/web.py": """import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from app.config.settings import APP_TITLE, BOOKS_FILE, DELIMITER, HOST, PORT, STATIC_DIR, TEMPLATES_DIR
from app.services.library import LibraryService
from app.utils.helpers import validate_non_empty, validate_year


library_service = LibraryService(storage_path=BOOKS_FILE, delimiter=DELIMITER)


class LibraryRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed_url = urlparse(self.path)

        if parsed_url.path == "/":
            self._send_html(TEMPLATES_DIR / "index.html")
            return

        if parsed_url.path == "/static/styles.css":
            self._send_file(STATIC_DIR / "styles.css", "text/css; charset=utf-8")
            return

        if parsed_url.path == "/static/app.js":
            self._send_file(STATIC_DIR / "app.js", "application/javascript; charset=utf-8")
            return

        if parsed_url.path == "/api/books":
            books = [book.to_dict() for book in library_service.get_all_books()]
            self._send_json({"books": books, "count": len(books)})
            return

        if parsed_url.path == "/api/books/search":
            query = parse_qs(parsed_url.query).get("q", [""])[0]
            books = [book.to_dict() for book in library_service.search_books(query)]
            self._send_json({"books": books, "count": len(books), "query": query})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Страница не найдена.")

    def do_POST(self) -> None:
        if self.path != "/api/books":
            self.send_error(HTTPStatus.NOT_FOUND, "Маршрут не найден.")
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length).decode("utf-8")

        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError:
            self._send_json({"error": "Некорректный JSON."}, status=HTTPStatus.BAD_REQUEST)
            return

        try:
            title = validate_non_empty(str(payload.get("title", "")), "Название")
            author = validate_non_empty(str(payload.get("author", "")), "Автор")
            year = validate_year(str(payload.get("year", "")))
        except ValueError as error:
            self._send_json({"error": str(error)}, status=HTTPStatus.BAD_REQUEST)
            return

        book = library_service.add_book(title, author, year)
        library_service.save_books()
        self._send_json(
            {
                "message": "Книга успешно добавлена.",
                "book": book.to_dict(),
            },
            status=HTTPStatus.CREATED,
        )

    def log_message(self, format: str, *args) -> None:
        return

    def _send_html(self, path: Path) -> None:
        self._send_file(path, "text/html; charset=utf-8")

    def _send_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Файл не найден.")
            return

        content = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_server() -> None:
    server = ThreadingHTTPServer((HOST, PORT), LibraryRequestHandler)
    print(f"{APP_TITLE} запущен: http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        library_service.save_books()
""",
    "app/templates/index.html": """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Library Flow</title>
    <link rel="stylesheet" href="/static/styles.css">
</head>
<body>
    <div class="page-shell">
        <header class="hero">
            <div class="hero-copy">
                <p class="eyebrow">Digital Library Desk</p>
                <h1>Library Flow</h1>
                <p class="hero-text">
                    Удобный браузерный каталог для добавления, поиска и хранения книг
                    в одном аккуратном пространстве.
                </p>
            </div>
            <div class="hero-stats">
                <div class="stat-card">
                    <span class="stat-label">Всего книг</span>
                    <strong id="book-count">0</strong>
                </div>
                <div class="stat-card accent">
                    <span class="stat-label">Хранилище</span>
                    <strong>Локальный файл</strong>
                </div>
            </div>
        </header>

        <main class="content-grid">
            <section class="panel panel-form">
                <div class="panel-head">
                    <p class="panel-kicker">Добавление</p>
                    <h2>Новая книга</h2>
                </div>

                <form id="book-form" class="book-form">
                    <label>
                        <span>Название</span>
                        <input id="title" name="title" type="text" placeholder="Например, Мастер и Маргарита" required>
                    </label>
                    <label>
                        <span>Автор</span>
                        <input id="author" name="author" type="text" placeholder="Например, Михаил Булгаков" required>
                    </label>
                    <label>
                        <span>Год издания</span>
                        <input id="year" name="year" type="number" min="1" placeholder="Например, 1967" required>
                    </label>
                    <button type="submit">Сохранить книгу</button>
                </form>

                <div id="form-message" class="message" aria-live="polite"></div>
            </section>

            <section class="panel panel-library">
                <div class="panel-head row">
                    <div>
                        <p class="panel-kicker">Каталог</p>
                        <h2>Поиск и просмотр</h2>
                    </div>
                    <label class="search-box">
                        <span class="search-label">Поиск</span>
                        <input id="search-input" type="search" placeholder="Название или автор">
                    </label>
                </div>

                <div id="library-state" class="library-state">Загружаем каталог...</div>
                <div id="books-grid" class="books-grid"></div>
            </section>
        </main>
    </div>

    <script src="/static/app.js"></script>
</body>
</html>
""",
    "app/static/styles.css": """:root {
    --bg: #f3eadf;
    --panel: rgba(255, 250, 244, 0.88);
    --panel-strong: #fffaf4;
    --text: #2a211b;
    --muted: #6f6257;
    --line: rgba(74, 54, 36, 0.12);
    --brand: #8c4f2b;
    --brand-dark: #5b2f18;
    --accent: #d7a86e;
    --success: #1f6b4f;
    --shadow: 0 20px 60px rgba(73, 51, 34, 0.16);
}

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    min-height: 100vh;
    font-family: "Palatino Linotype", "Book Antiqua", Georgia, serif;
    color: var(--text);
    background:
        radial-gradient(circle at top left, rgba(215, 168, 110, 0.28), transparent 28%),
        radial-gradient(circle at right, rgba(140, 79, 43, 0.14), transparent 24%),
        linear-gradient(135deg, #f6efe7 0%, #f0e2d3 52%, #ead7c4 100%);
}

body::before,
body::after {
    content: "";
    position: fixed;
    inset: auto;
    border-radius: 50%;
    pointer-events: none;
    filter: blur(10px);
}

body::before {
    width: 280px;
    height: 280px;
    top: 5%;
    right: 5%;
    background: rgba(215, 168, 110, 0.22);
}

body::after {
    width: 240px;
    height: 240px;
    bottom: 8%;
    left: 4%;
    background: rgba(140, 79, 43, 0.14);
}

.page-shell {
    width: min(1180px, calc(100% - 32px));
    margin: 0 auto;
    padding: 40px 0 56px;
}

.hero {
    display: grid;
    grid-template-columns: 1.5fr 0.9fr;
    gap: 24px;
    align-items: stretch;
    margin-bottom: 28px;
}

.hero-copy,
.hero-stats,
.panel {
    background: var(--panel);
    backdrop-filter: blur(18px);
    border: 1px solid rgba(255, 255, 255, 0.58);
    border-radius: 28px;
    box-shadow: var(--shadow);
}

.hero-copy {
    padding: 34px 34px 30px;
}

.eyebrow,
.panel-kicker,
.stat-label,
.search-label {
    text-transform: uppercase;
    letter-spacing: 0.16em;
    font-size: 0.74rem;
    color: var(--muted);
}

.hero h1 {
    margin: 12px 0 14px;
    font-size: clamp(2.6rem, 5vw, 4.7rem);
    line-height: 0.94;
    color: var(--brand-dark);
}

.hero-text {
    max-width: 620px;
    margin: 0;
    font-size: 1.05rem;
    line-height: 1.7;
    color: var(--muted);
}

.hero-stats {
    display: grid;
    gap: 18px;
    padding: 20px;
}

.stat-card {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 10px;
    min-height: 132px;
    padding: 22px 24px;
    border-radius: 22px;
    background: var(--panel-strong);
    border: 1px solid var(--line);
}

.stat-card strong {
    font-size: 2rem;
    color: var(--brand-dark);
}

.stat-card.accent {
    background: linear-gradient(135deg, #8c4f2b, #c07a44);
}

.stat-card.accent .stat-label,
.stat-card.accent strong {
    color: #fff8f2;
}

.content-grid {
    display: grid;
    grid-template-columns: 360px 1fr;
    gap: 24px;
}

.panel {
    padding: 26px;
}

.panel-head h2 {
    margin: 6px 0 0;
    font-size: 1.8rem;
    color: var(--brand-dark);
}

.panel-head.row {
    display: flex;
    justify-content: space-between;
    gap: 20px;
    align-items: end;
}

.book-form {
    display: grid;
    gap: 16px;
    margin-top: 22px;
}

.book-form label,
.search-box {
    display: grid;
    gap: 8px;
}

input,
button {
    font: inherit;
}

input {
    width: 100%;
    padding: 14px 16px;
    border: 1px solid rgba(105, 85, 67, 0.18);
    border-radius: 16px;
    background: rgba(255, 255, 255, 0.76);
    color: var(--text);
    outline: none;
    transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
}

input:focus {
    border-color: rgba(140, 79, 43, 0.56);
    box-shadow: 0 0 0 4px rgba(140, 79, 43, 0.12);
    transform: translateY(-1px);
}

button {
    border: 0;
    border-radius: 18px;
    padding: 15px 18px;
    font-weight: 700;
    color: #fffaf6;
    background: linear-gradient(135deg, #8c4f2b, #b86f3f);
    cursor: pointer;
    transition: transform 0.2s ease, box-shadow 0.2s ease, filter 0.2s ease;
}

button:hover {
    transform: translateY(-2px);
    box-shadow: 0 16px 30px rgba(140, 79, 43, 0.24);
    filter: saturate(1.05);
}

.message {
    min-height: 24px;
    margin-top: 18px;
    color: var(--muted);
}

.message.success {
    color: var(--success);
}

.message.error {
    color: #9b2f2f;
}

.library-state {
    margin: 22px 0 12px;
    color: var(--muted);
}

.books-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 18px;
}

.book-card {
    padding: 20px;
    border-radius: 22px;
    background: var(--panel-strong);
    border: 1px solid var(--line);
    box-shadow: 0 14px 30px rgba(73, 51, 34, 0.08);
    transform: translateY(8px);
    opacity: 0;
    animation: card-rise 0.45s ease forwards;
}

.book-card h3 {
    margin: 0 0 10px;
    font-size: 1.25rem;
    color: var(--brand-dark);
}

.book-meta {
    margin: 0;
    color: var(--muted);
    line-height: 1.55;
}

@keyframes card-rise {
    to {
        transform: translateY(0);
        opacity: 1;
    }
}

@media (max-width: 920px) {
    .hero,
    .content-grid {
        grid-template-columns: 1fr;
    }

    .panel-head.row {
        align-items: stretch;
        flex-direction: column;
    }
}

@media (max-width: 640px) {
    .page-shell {
        width: min(100% - 20px, 1180px);
        padding-top: 18px;
    }

    .hero-copy,
    .panel {
        padding: 22px;
        border-radius: 22px;
    }

    .hero h1 {
        font-size: 2.4rem;
    }
}
""",
    "app/static/app.js": """const form = document.getElementById("book-form");
const message = document.getElementById("form-message");
const searchInput = document.getElementById("search-input");
const booksGrid = document.getElementById("books-grid");
const libraryState = document.getElementById("library-state");
const bookCount = document.getElementById("book-count");

async function fetchBooks(query = "") {
    const endpoint = query
        ? `/api/books/search?q=${encodeURIComponent(query)}`
        : "/api/books";

    libraryState.textContent = "Обновляем каталог...";

    try {
        const response = await fetch(endpoint);
        const data = await response.json();
        renderBooks(data.books || [], query);
    } catch (error) {
        libraryState.textContent = "Не удалось загрузить каталог.";
    }
}

function renderBooks(books, query = "") {
    bookCount.textContent = String(books.length);

    if (!books.length) {
        booksGrid.innerHTML = "";
        libraryState.textContent = query
            ? "По вашему запросу ничего не найдено."
            : "Каталог пока пуст. Добавьте первую книгу.";
        return;
    }

    libraryState.textContent = query
        ? `Найдено книг: ${books.length}`
        : "Все книги каталога";

    booksGrid.innerHTML = books
        .map(
            (book, index) => `
                <article class="book-card" style="animation-delay:${index * 0.04}s">
                    <h3>${escapeHtml(book.title)}</h3>
                    <p class="book-meta">Автор: ${escapeHtml(book.author)}</p>
                    <p class="book-meta">Год: ${escapeHtml(String(book.year))}</p>
                </article>
            `
        )
        .join("");
}

function setMessage(text, type = "") {
    message.textContent = text;
    message.className = type ? `message ${type}` : "message";
}

function escapeHtml(value) {
    return value
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const payload = {
        title: document.getElementById("title").value.trim(),
        author: document.getElementById("author").value.trim(),
        year: document.getElementById("year").value.trim(),
    };

    try {
        const response = await fetch("/api/books", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify(payload),
        });

        const data = await response.json();

        if (!response.ok) {
            setMessage(data.error || "Не удалось добавить книгу.", "error");
            return;
        }

        form.reset();
        setMessage(data.message || "Книга добавлена.", "success");
        await fetchBooks(searchInput.value.trim());
    } catch (error) {
        setMessage("Ошибка сети. Повторите попытку.", "error");
    }
});

searchInput.addEventListener("input", (event) => {
    fetchBooks(event.target.value.trim());
});

fetchBooks();
""",
    "data/books.txt": "",
    "requirements.txt": """# No external dependencies
""",
    "README.md": """# Library Flow

Браузерное приложение на Python для управления каталогом книг библиотеки.

## Возможности

- Добавление новых книг
- Просмотр всего каталога
- Поиск по части названия или автора без учета регистра
- Автоматическое сохранение в текстовый файл
- Красивый локальный веб-интерфейс без внешних зависимостей

## Запуск

```bash
python main.py
```

После запуска открой в браузере `http://127.0.0.1:8081`.

## Генератор структуры

```bash
python scaffold_project.py
```
""",
    "main.py": """from app.routes.web import run_server


if __name__ == "__main__":
    run_server()
""",
}


def write_file(base_dir: Path, relative_path: str, content: str) -> None:
    target = base_dir / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    for relative_path, content in FILES.items():
        write_file(base_dir, relative_path, content)
    print(f"Структура проекта создана в: {base_dir}")


if __name__ == "__main__":
    main()
