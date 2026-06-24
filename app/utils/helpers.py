from datetime import datetime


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
