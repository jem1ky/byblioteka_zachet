from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
BOOKS_FILE = DATA_DIR / "books.txt"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"
DELIMITER = ";"
APP_TITLE = "Library Flow"
HOST = "127.0.0.1"
PORT = 8000
