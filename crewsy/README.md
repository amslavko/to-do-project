# to-do-project
Diploma project: a to-do application for organizing tasks and setting their priorities. A convenient tool for improving workflow in companies and teams of any field.
vova lohwerw
adsssssssssssssssss

## Запуск (Docker)

```bash
cp .env.example .env          # один раз
docker compose up --build -V  # -V пересоздаёт node_modules, если менялся package.json
```

- Фронтенд: http://localhost:5173 (запросы `/api` проксируются на бэкенд)
- Бэкенд API: http://localhost:5000/api
- Миграции БД применяются автоматически при старте бэкенда (`flask db upgrade`).
- Приглашения: ссылка вида `http://localhost:5173/invite/project/<token>` (или `/invite/group/<token>`).
