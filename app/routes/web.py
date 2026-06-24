import json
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
