# Dota Tinder

[![GitHub template](https://img.shields.io/badge/GitHub-Template-blue?logo=github)](https://github.com/)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-yellow.svg)](https://conventionalcommits.org)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

Дипломный проект о поиске напарников для Dota 2. В текущей версии доступны регистрация, вход и редактирование своего профиля.

---

## 📋 Паспорт проекта

| Параметр | Значение |
| :--- | :--- |
| **Тема проекта** | *Тиндер для дотеров* |
| **Студент** | Бекиров Андрей Андреевич |
| **Курс / Группа** | 3 курс Группа Краснодарская |
| **Преподаватель** | Ярош Павел Владимирович |
| **Учебный год** | 2026 / 2027 |

---

## 🛠 Технологический стек

- **Backend** — Python 3.12, Flask, SQLAlchemy
- **Интерфейс** — Jinja, HTML и CSS
- **Хранилище** — SQLite
- **Запуск и проверки** — Docker Compose и GitHub Actions

---

## Быстрый старт

Скопируйте `.env.example` в `.env` (`cp .env.example .env` или `Copy-Item .env.example .env` в PowerShell).
Сгенерируйте два ключа с помощью Python 3.12 и заполните соответствующие поля в `.env`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
python -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Первая команда выдаёт `SECRET_KEY`, вторая — `ENCRYPTION_KEY`. Сохраняйте ключ шифрования между запусками, иначе приложение не сможет прочитать ранее сохранённые контакты.

### Docker

```bash
docker compose up --build
```

Приложение доступно на `http://127.0.0.1:8080`. Порт можно задать в `APP_PORT`. База SQLite хранится в томе Compose `app_data`.

### Python без Docker

Создайте и активируйте виртуальное окружение Python 3.12. Затем выполните:

```bash
python -m pip install -r requirements.txt
python src/app.py
```

SQLite создаст `src/dota_tinder.db` при первом запуске. Для этой версии используйте новую базу. Для переноса контактов со старой схемы нужна отдельная миграция.

---

## 📁 Структура репозитория

```text
├── .github/
│   ├── workflows/
│   │   └── check-pr.yml         # Автоматическая проверка гигиены PR (секреты, .env)
│   ├── ISSUE_TEMPLATE/
│   │   ├── 01_stage.md          # Шаблон сдачи контрольного этапа
│   │   └── 02_question.md       # Шаблон вопроса преподавателю / проблемы
│   └── PULL_REQUEST_TEMPLATE.md # Шаблон сдачи этапа через PR на проверку
├── docs/                        # Пояснительная записка и сопроводительные материалы
│   ├── diagrams/                # Исходники архитектурных диаграмм и схем БД
│   └── README.md                # Требования к оформлению проектной документации
├── src/                         # Исходный код разрабатываемой системы
├── .editorconfig                # Единые правила форматирования кода (UTF-8, LF)
├── .env.example                 # Пример конфигурационных переменных
├── .gitignore                   # Защита от мусора и утечек секретов
├── CONTRIBUTING.md              # Регламент разработки, Git Flow и защита main
├── docker-compose.yml           # Запуск приложения и том SQLite
├── Dockerfile                   # Образ Flask-приложения
├── GUIDELINE.md                 # Пошаговое руководство от клонирования до защиты
├── LICENSE                      # Лицензия MIT
├── Makefile                     # Команды установки, запуска и проверки синтаксиса
├── README.md                    # Паспорт проекта и инструкции
└── setup.sh                     # Скрипт создания шаблона в организации GitHub
```

---

## 📖 Руководство и регламент работы

- **Пошаговое руководство для студента:** [GUIDELINE.md](GUIDELINE.md) — подробный разбор всего цикла работы: создание репозитория, сдача этапов, прохождение ревью, решение типовых проблем с Git.
- **Правила веток и коммитов:** [CONTRIBUTING.md](CONTRIBUTING.md) — краткий регламент именования веток (`stage/`, `fix/`, `docs/`) и сообщений коммитов (`feat:`, `fix:`, `docs:`).
