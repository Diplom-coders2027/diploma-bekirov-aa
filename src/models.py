
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


class User(db.Model, UserMixin):
    __tablename__ = "users"

    # Уникальный идентификатор пользователя
    id = db.Column(db.Integer, primary_key=True)

    # Основная информация
    nickname = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

    # Хэш пароля Argon2id
    password_hash = db.Column(db.String(255), nullable=False)

    # Игровая информация
    mmr = db.Column(db.Integer, default=0, nullable=False)
    roles = db.Column(db.String(120), nullable=True)
    has_mic = db.Column(db.Boolean, default=False, nullable=False)
    age = db.Column(db.Integer, nullable=True)
    timezone = db.Column(db.String(50), nullable=True)
    playtime = db.Column(db.String(100), nullable=True)

    # Зашифрованные контакты AES-256-GCM
    telegram = db.Column(db.LargeBinary, nullable=True)
    discord = db.Column(db.LargeBinary, nullable=True)

    def __repr__(self):
        return f"<User {self.nickname}>"
