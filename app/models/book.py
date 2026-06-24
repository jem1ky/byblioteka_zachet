from dataclasses import dataclass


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
