
import os
from pathlib import Path

from dotenv import load_dotenv

# Загружаем .env до импорта crypto.py
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import (
    LoginManager,
    login_user,
    login_required,
    logout_user,
    current_user
)

from flask_wtf.csrf import CSRFProtect

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError

from email_validator import validate_email, EmailNotValidError

from cryptography.exceptions import InvalidTag

from models import db, User
from crypto import encrypt_data, decrypt_data


# Создаём приложение
app = Flask(__name__)


# Настройка секретного ключа Flask
secret_key = os.getenv("SECRET_KEY")

if not secret_key:
    raise RuntimeError("SECRET_KEY is not set in .env")

app.config["SECRET_KEY"] = secret_key


# Настройки cookies
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False  # Для локального HTTP


# Настройка базы данных
db_path = Path(__file__).resolve().parent / "dota_tinder.db"

default_db = f"sqlite:///{db_path.as_posix()}"

app.config["SQLALCHEMY_DATABASE_URI"] = (
    os.getenv("DATABASE_URL") or default_db
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# Подключаем SQLAlchemy
db.init_app(app)


# Подключаем CSRF один раз
csrf = CSRFProtect(app)


# Настраиваем Argon2id
ph = PasswordHasher(type=Type.ID)


# Настраиваем Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):

    try:
        return db.session.get(User, int(user_id))

    except (ValueError, TypeError):
        return None


# -----------------------------
# ГЛАВНАЯ СТРАНИЦА
# -----------------------------

@app.route("/")
def index():
    return render_template("index.html")


# -----------------------------
# РЕГИСТРАЦИЯ
# -----------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":

        raw_email = (request.form.get("email") or "").strip()
        nickname = (request.form.get("nickname") or "").strip()
        password = request.form.get("password") or ""

        # Проверяем email
        try:
            email_info = validate_email(
                raw_email,
                check_deliverability=False
            )
            normalized_email = email_info.normalized

        except EmailNotValidError:
            flash("Введите корректный email!", "error")
            return redirect(url_for("register"))

        # Проверяем никнейм
        if not nickname:
            flash("Введите никнейм!", "error")
            return redirect(url_for("register"))

        if len(nickname) > 80:
            flash("Никнейм слишком длинный!", "error")
            return redirect(url_for("register"))

        # Проверяем пароль
        if len(password) < 8 or len(password) > 128:
            flash(
                "Пароль должен содержать от 8 до 128 символов!",
                "error"
            )
            return redirect(url_for("register"))

        # Проверяем уникальность email
        existing_email = User.query.filter_by(
            email=normalized_email
        ).first()

        if existing_email:
            flash("Этот email уже зарегистрирован!", "error")
            return redirect(url_for("register"))

        # Проверяем уникальность никнейма
        existing_nickname = User.query.filter_by(
            nickname=nickname
        ).first()

        if existing_nickname:
            flash("Этот никнейм уже занят!", "error")
            return redirect(url_for("register"))

        # Хэшируем пароль через Argon2id
        hashed_password = ph.hash(password)

        new_user = User(
            email=normalized_email,
            nickname=nickname,
            password_hash=hashed_password
        )

        try:
            db.session.add(new_user)
            db.session.commit()

            flash(
                "Регистрация прошла успешно! Теперь войдите.",
                "success"
            )

            return redirect(url_for("login"))

        except Exception:
            db.session.rollback()

            app.logger.exception("Registration failed")

            flash(
                "Не удалось создать аккаунт. Попробуйте позже.",
                "error"
            )

            return redirect(url_for("register"))

    return render_template("register.html")


# -----------------------------
# АВТОРИЗАЦИЯ
# -----------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":

        raw_email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""

        # Проверяем формат email
        try:
            normalized_email = validate_email(
                raw_email,
                check_deliverability=False
            ).normalized

        except EmailNotValidError:
            flash("Неверный email или пароль!", "error")
            return render_template("login.html")

        user = User.query.filter_by(
            email=normalized_email
        ).first()

        # Не раскрываем, существует ли такой email
        if user is None:
            flash("Неверный email или пароль!", "error")
            return render_template("login.html")

        try:
            # Проверяем пароль
            ph.verify(user.password_hash, password)

            # Обновляем параметры хэша при необходимости
            if ph.check_needs_rehash(user.password_hash):

                user.password_hash = ph.hash(password)
                db.session.commit()

            # Создаём авторизованную сессию
            login_user(user)

            return redirect(url_for("index"))

        except VerifyMismatchError:
            flash("Неверный email или пароль!", "error")

        except Exception:
            db.session.rollback()

            app.logger.exception("Login verification failed")

            flash(
                "Не удалось выполнить вход. Попробуйте позже.",
                "error"
            )

    return render_template("login.html")


# -----------------------------
# ВЫХОД ИЗ АККАУНТА
# -----------------------------

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash("Вы вышли из аккаунта.", "success")

    return redirect(url_for("login"))


# -----------------------------
# ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ
# -----------------------------

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    if request.method == "POST":

        raw_mmr = (request.form.get("mmr") or "").strip()
        raw_age = (request.form.get("age") or "").strip()

        # Проверяем MMR и возраст
        try:
            mmr = int(raw_mmr) if raw_mmr else 0
            age = int(raw_age) if raw_age else None

        except ValueError:
            flash("MMR и возраст должны быть числами!", "error")
            return redirect(url_for("profile"))

        if mmr < 0:
            flash("MMR не может быть отрицательным!", "error")
            return redirect(url_for("profile"))

        if age is not None and not 13 <= age <= 100:
            flash("Укажите допустимый возраст от 13 до 100 лет!", "error")
            return redirect(url_for("profile"))

        # Получаем остальные игровые данные
        roles = (request.form.get("roles") or "").strip()
        timezone = (request.form.get("timezone") or "").strip()
        playtime = (request.form.get("playtime") or "").strip()

        if len(roles) > 120 or len(timezone) > 50 or len(playtime) > 100:
            flash("Некоторые поля профиля слишком длинные!", "error")
            return redirect(url_for("profile"))

        has_mic = request.form.get("has_mic") == "on"

        # Получаем контакты
        telegram = (request.form.get("telegram") or "").strip()
        discord = (request.form.get("discord") or "").strip()

        if len(telegram) > 255 or len(discord) > 255:
            flash("Контакт слишком длинный!", "error")
            return redirect(url_for("profile"))

        # Обновляем игровые данные
        current_user.mmr = mmr
        current_user.age = age
        current_user.roles = roles
        current_user.timezone = timezone
        current_user.playtime = playtime
        current_user.has_mic = has_mic

        # Шифруем контакты
        current_user.telegram = encrypt_data(telegram)
        current_user.discord = encrypt_data(discord)

        try:
            db.session.commit()

            flash("Профиль успешно обновлён!", "success")

        except Exception:
            db.session.rollback()

            app.logger.exception("Profile update failed")

            flash(
                "Не удалось сохранить профиль. Попробуйте позже.",
                "error"
            )

        return redirect(url_for("profile"))

    # GET: расшифровываем собственные контакты пользователя
    try:
        decrypted_tg = decrypt_data(current_user.telegram)
        decrypted_ds = decrypt_data(current_user.discord)

    except (InvalidTag, ValueError):
        app.logger.exception(
            "Unable to decrypt contacts for user_id=%s",
            current_user.id
        )

        decrypted_tg = None
        decrypted_ds = None

        flash(
            "Не удалось расшифровать контакты. Проверьте ключ шифрования.",
            "error"
        )

    return render_template(
        "profile.html",
        decrypted_tg=decrypted_tg,
        decrypted_ds=decrypted_ds
    )


# -----------------------------
# ЗАПУСК ПРИЛОЖЕНИЯ
# -----------------------------

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(
        host=os.getenv("APP_HOST", "127.0.0.1"),
        port=int(os.getenv("APP_PORT", "8080")),
        debug=False
    )
