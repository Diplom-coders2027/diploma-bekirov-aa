from pathlib import Path
from datetime import datetime
import sqlite3

from sqlalchemy import inspect

from app import app
from models import db


NEW_COLUMNS = {
    "playtime_start": "VARCHAR(5)",
    "playtime_end": "VARCHAR(5)",
    "max_contact": "BLOB",
    "vk_calls_contact": "BLOB",
    "voice_platform": "VARCHAR(20)",
    "steam_contact": "BLOB",
    "other_contact": "BLOB",
    "voice_platform_other": "VARCHAR(50)",
    "cover_filename": "VARCHAR(255)",
    "cover_media_type": "VARCHAR(10)",
    "bio": "TEXT",
}


def migrate():
    with app.app_context():

        if db.engine.dialect.name != "sqlite":
            raise RuntimeError("Требуется SQLite.")

        database = db.engine.url.database

        if not database:
            raise RuntimeError("Не удалось определить путь к базе.")

        db_path = Path(database).resolve()

        if not db_path.is_file():
            raise FileNotFoundError(f"База не найдена: {db_path}")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        backup_path = db_path.with_name(
            f"{db_path.stem}_backup_{timestamp}{db_path.suffix}"
        )

        # Создаём резервную копию базы
        with sqlite3.connect(str(db_path)) as source:
            with sqlite3.connect(str(backup_path)) as backup:
                source.backup(backup)

        print(f"Резервная копия: {backup_path}")

        inspector = inspect(db.engine)
        tables = inspector.get_table_names()

        if "users" not in tables:
            raise RuntimeError("Таблица users не найдена.")

        existing_columns = {
            column["name"]
            for column in inspector.get_columns("users")
        }

        added_columns = []

        with db.engine.begin() as connection:

            for column_name, column_type in NEW_COLUMNS.items():

                if column_name in existing_columns:
                    print(f"[УЖЕ ЕСТЬ] {column_name}")
                    continue

                connection.exec_driver_sql(
                    f'ALTER TABLE "users" '
                    f'ADD COLUMN "{column_name}" {column_type}'
                )

                added_columns.append(column_name)

                print(f"[ДОБАВЛЕНО] {column_name}")

        print("\nМиграция завершена!")
        print(f"Добавлено столбцов: {len(added_columns)}")
        print(f"База данных: {db_path}")


if __name__ == "__main__":
    migrate()