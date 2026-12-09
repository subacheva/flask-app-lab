# База даних

Робоча SQLite-база: `instance/data.sqlite`. Схемою керує Flask-Migrate/Alembic. Поточна міграція Book Circle — `b1c55fcfcd8a`, попередня — `fe91f634269e`.

| Таблиця | Основні дані |
|---|---|
| `users` | Email, ім’я, хеш пароля, біографія, жанри, автори, аватар, дата вступу, роль, блокування, налаштування листів |
| `profiles` | Відображуване ім’я; зв’язок 1:1 із користувачем |
| `posts` | Назва справи, книжка, автор книжки, опис, зображення, жанр, складність, спойлери, автор, статус, правильна теорія |
| `comments` | Теорія, автор, справа, батьківська теорія, дата створення та зміни |
| `follows` | Підписник, автор і дата; унікальна пара |
| `likes` | Вподобання справи; унікальна пара учасник/справа |
| `comment_likes` | Підтримка теорії; унікальна пара учасник/теорія |
| `bookmarks` | Збережена справа; унікальна пара учасник/справа |
| `notifications` | Отримувач, ініціатор, тип, текст, посилання, прочитання й час |
| `tags`, `post_tags` | Тематичні теги та зв’язок M:N зі справами |
| `reports` | Автор скарги, справа або теорія, причина, статус і дата |
| `achievements`, `user_achievements` | Каталог досягнень і записи про їх отримання |
| `categories`, `products` | Таблиці Products Blueprint із попередніх робіт |

## ER-діаграма

```mermaid
erDiagram
    USERS ||--|| PROFILES : owns
    USERS ||--o{ POSTS : authors
    USERS ||--o{ COMMENTS : writes
    POSTS ||--o{ COMMENTS : discusses
    COMMENTS ||--o{ COMMENTS : replies
    POSTS }o--o| COMMENTS : solved_by
    USERS ||--o{ FOLLOWS : follower
    USERS ||--o{ FOLLOWS : followed
    USERS ||--o{ LIKES : reacts
    POSTS ||--o{ LIKES : receives
    USERS ||--o{ COMMENT_LIKES : supports
    COMMENTS ||--o{ COMMENT_LIKES : receives
    USERS ||--o{ BOOKMARKS : saves
    POSTS ||--o{ BOOKMARKS : saved_in
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ NOTIFICATIONS : initiates
    POSTS ||--o{ NOTIFICATIONS : references
    COMMENTS ||--o{ NOTIFICATIONS : references
    USERS ||--o{ REPORTS : files
    POSTS ||--o{ REPORTS : reported
    COMMENTS ||--o{ REPORTS : reported
    POSTS }o--o{ TAGS : tagged
    USERS }o--o{ ACHIEVEMENTS : earns
```

Унікальні обмеження не дають дублювати підписки, реакції, закладки чи досягнення. Видалення справи прибирає пов’язані теорії й соціальні записи. Якщо видалити позначену розгадку, статус справи повертається до відкритого.
