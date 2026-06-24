const form = document.getElementById("book-form");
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
