
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


class User(db.Model, UserMixin):
    __tablename__ = "users"

    # Основная информация
    id = db.Column(db.Integer, primary_key=True)

    nickname = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

    # Хэш пароля Argon2id
    password_hash = db.Column(db.String(255), nullable=False)

    # Игровая информация
    mmr = db.Column(db.Integer, default=0, nullable=False)
    roles = db.Column(db.String(120), nullable=True)
        # Описание игрока
    bio = db.Column(
        db.Text,
        nullable=True
    )
    age = db.Column(db.Integer, nullable=True)
    has_mic = db.Column(db.Boolean, default=False, nullable=False)
    timezone = db.Column(db.String(50), nullable=True)

    # Старое поле для совместимости
    playtime = db.Column(db.String(100), nullable=True)

    # Новое расписание
    playtime_start = db.Column(db.String(5), nullable=True)
    playtime_end = db.Column(db.String(5), nullable=True)

    # Зашифрованные контакты
    telegram = db.Column(db.LargeBinary, nullable=True)
    discord = db.Column(db.LargeBinary, nullable=True)
    max_contact = db.Column(db.LargeBinary, nullable=True)
    vk_calls_contact = db.Column(db.LargeBinary, nullable=True)
    steam_contact = db.Column(db.LargeBinary, nullable=True)
    other_contact = db.Column(db.LargeBinary, nullable=True)

    # Предпочитаемая платформа
    # discord / vk_calls / max / steam / dota2 / other
    voice_platform = db.Column(db.String(20), nullable=True)

    # Название пользовательской платформы
    voice_platform_other = db.Column(db.String(50), nullable=True)
        # =====================================
    # МЕДИАФАЙЛЫ ПРОФИЛЯ
    # =====================================

    # Имя загруженного файла
    cover_filename = db.Column(
        db.String(255),
        nullable=True
    )

    # Тип обложки: image или video
    cover_media_type = db.Column(
        db.String(10),
        nullable=True
    )
    def __repr__(self):
        return f"<User {self.nickname}>"


class Like(db.Model):
    __tablename__ = "likes"

    id = db.Column(db.Integer, primary_key=True)

    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    receiver_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "sender_id",
            "receiver_id",
            name="uq_like_sender_receiver"
        ),
        db.CheckConstraint(
            "sender_id != receiver_id",
            name="ck_like_no_self"
        ),
    )

# =========================================
# СИСТЕМА ПРОПУСКОВ ИГРОКОВ
# =========================================

class Skip(db.Model):
    __tablename__ = "skips"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Кто пропустил игрока
    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Кого пропустили
    receiver_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Защита от повторных пропусков
    __table_args__ = (
        db.UniqueConstraint(
            "sender_id",
            "receiver_id",
            name="uq_skip_sender_receiver"
        ),

        db.CheckConstraint(
            "sender_id != receiver_id",
            name="ck_skip_no_self"
        ),
    )
