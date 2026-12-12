# 1409 Docs

Локальный MVP базы публичной школьной документации. Python 3.10+, Flask, SQLite, Jinja, CSS, JS. Без демонстрационных документов и стандартного пароля.

## Запуск (macOS/Linux)

```sh
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
flask --app app create-admin admin
flask --app app run
```

Сайт: http://127.0.0.1:5000/ ; управление: /admin. Пароль задаётся при создании администратора (минимум 12 символов).

Содержимое документов — обычный текст, не HTML. Черновики не доступны публично. Опубликованные документы доступны любому посетителю: не публикуйте персональные данные, закрытые документы и данные учеников.

Для production: постоянный SECRET_KEY, HTTPS=1, HTTPS-прокси с ограничением попыток входа, persistent volume для instance/, резервные копии SQLite, отдельный пользователь ОС, аудит безопасности. Запуск: gunicorn --workers 2 --bind 0.0.0.0:8000 app:app. Не используйте dev server в production. При росте нагрузки рассмотрите PostgreSQL. Нет загрузки вложений, ролей, истории версий и внутреннего доступа — это MVP.

## v2.0 — Redesign
Новый адаптивный интерфейс, локальные SVG-иконки, поиск в диалоге (Ctrl/⌘ K), фильтры управления, ранняя установка темы, анимации с prefers-reduced-motion. Исправлено хеширование для Python без scrypt. Схема SQLite не изменена. Перед обновлением сохраните instance/docs.sqlite и SECRET_KEY. Не публикуйте приватные документы: публикации доступны всем.

Референсы: https://material-web.dev/theming/material-theming/ · https://linear.app/now/behind-the-latest-design-refresh · https://habr.com/ru/companies/tbank/articles/853498/

## Workspace v3
Компактная главная, Docs Studio, мобильная нижняя навигация, панель форматирования и безопасный предпросмотр. Форматирование ограничено заголовками, жирным текстом и маркированными строками; произвольный HTML экранируется. Схема базы не изменена.
