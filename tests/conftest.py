
import os
import sys
from pathlib import Path

import pytest

# Находим корневую папку проекта
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Добавляем папку src, чтобы Python находил app.py и models.py
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# Отдельные настройки для тестов
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["WTF_CSRF_ENABLED"] = "False"

# Тестовый ключ шифрования
import base64

TEST_KEY = base64.urlsafe_b64encode(
    b"0123456789abcdef0123456789abcdef"
).decode("ascii")

os.environ["ENCRYPTION_KEY"] = TEST_KEY


# Импортируем приложение после настройки переменных окружения
import app as app_module
from models import db


@pytest.fixture()
def app():
    app_module.app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SQLALCHEMY_DATABASE_URI="sqlite://"
    )

    with app_module.app.app_context():
        db.create_all()

        yield app_module.app

        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
