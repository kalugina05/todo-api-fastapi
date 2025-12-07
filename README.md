# TODO API with FastAPI, WebSocket and Background Tasks

## Описание проекта
Полноценный серверный backend на FastAPI, реализующий:
- REST API для управления списком задач (TODO-list)
- WebSocket-канал для уведомлений клиентов в реальном времени
- Фоновую задачу для парсинга данных с внешнего сайта
- Асинхронную работу с базой данных SQLite

## Технологии
- FastAPI - веб-фреймворк
- SQLAlchemy + aiosqlite - асинхронная работа с БД
- WebSocket - реальное время
- httpx + BeautifulSoup4 - парсинг данных
- Pydantic - валидация данных

## Установка

### 1. Клонирование репозитория
```bash
git clone https://github.com/kalugina05/todo-api-fastapi.git
cd todo-api-fastapi
