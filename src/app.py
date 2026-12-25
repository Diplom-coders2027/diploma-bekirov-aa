
import os
import uuid
from datetime import datetime
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from models import db, User, Like, Skip
from matching import calculate_compatibility
from crypto import encrypt_data, decrypt_data
from flask import abort, send_from_directory
from sqlalchemy import event
from zoneinfo import available_timezones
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

from models import db, User, Like
from crypto import encrypt_data, decrypt_data


# Создаём приложение
app = Flask(__name__)
# =====================================
# НАСТРОЙКИ ЗАГРУЗКИ МЕДИА
# =====================================

PROFILE_UPLOAD_DIR = PROJECT_ROOT / "uploads" / "profiles"

def validate_profile_media(data, extension):
    """
    Проверяет расширение и сигнатуру файла.
    Не доверяет MIME-типу, присланному браузером.
    """

    image_signatures = {
        ".jpg": data.startswith(b"\xff\xd8\xff"),
        ".jpeg": data.startswith(b"\xff\xd8\xff"),
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".webp": (
            len(data) >= 12
            and data.startswith(b"RIFF")
            and data[8:12] == b"WEBP"
        ),
    }

    video_signatures = {
        ".mp4": (
            len(data) >= 12
            and data[4:8] == b"ftyp"
        ),
        ".webm": data.startswith(b"\x1a\x45\xdf\xa3"),
    }

    if extension in image_signatures:
        if image_signatures[extension]:
            return "image"

    elif extension in video_signatures:
        if video_signatures[extension]:
            return "video"

    raise ValueError("Формат файла не поддерживается.")


# Максимальный размер всего HTTP-запроса
app.config["MAX_CONTENT_LENGTH"] = 22 * 1024 * 1024

# Ограничения отдельных файлов
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_VIDEO_SIZE = 20 * 1024 * 1024

ALLOWED_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp"
}

ALLOWED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".webm"
}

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


# Включаем проверку внешних ключей SQLite
with app.app_context():

    @event.listens_for(db.engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):

        if db.engine.dialect.name == "sqlite":
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.close()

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
# ПОИСК ИГРОКОВ
# -----------------------------



@app.route("/discover")
@login_required
def discover():

    # Получаем лайкнутых игроков.
    liked_ids = [
        like.receiver_id
        for like in Like.query.filter_by(
            sender_id=current_user.id
        ).all()
    ]

    # Получаем пропущенных игроков.
    skipped_ids = [
        skip.receiver_id
        for skip in Skip.query.filter_by(
            sender_id=current_user.id
        ).all()
    ]

    # Объединяем исключённых пользователей.
    excluded_ids = set(liked_ids + skipped_ids)

    # Исключаем самого себя.
    query = User.query.filter(
        User.id != current_user.id
    )

    # Исключаем уже просмотренных игроков.
    if excluded_ids:
        query = query.filter(
            ~User.id.in_(excluded_ids)
        )

    # Получаем кандидатов из базы данных.
    candidates = query.all()

    # Рассчитываем совместимость с каждым кандидатом.
    ranked_candidates = []

    for candidate in candidates:
        compatibility_result = calculate_compatibility(
            current_user,
            candidate
        )

        score = compatibility_result["score"]

        if score is not None:
            ranked_candidates.append(
                (score, candidate, compatibility_result)
            )

    # Сначала показываем наиболее совместимого игрока.
    ranked_candidates.sort(
        key=lambda item: (-item[0], item[1].id)
    )

    if ranked_candidates:
        _, player, compatibility = ranked_candidates[0]

    else:
        # Если данных для расчёта недостаточно,
        # сохраняем прежний подбор по MMR.
        player = min(
            candidates,
            key=lambda candidate: (
                candidate.mmr is None,
                -(candidate.mmr or 0),
                candidate.id
            ),
            default=None
        )

        compatibility = None

    return render_template(
        "discover.html",
        player=player,
        compatibility=compatibility
    )

# =========================================
# ЛАЙК ИГРОКА
# =========================================

@app.route("/like/<int:user_id>", methods=["POST"])
@login_required
def like_player(user_id):

    target = db.session.get(User, user_id)

    if target is None:
        flash("Игрок не найден!", "error")
        return redirect(url_for("discover"))

    if target.id == current_user.id:
        flash("Нельзя поставить лайк самому себе!", "error")
        return redirect(url_for("discover"))

    # Нельзя лайкнуть уже пропущенного игрока
    skipped = Skip.query.filter_by(
        sender_id=current_user.id,
        receiver_id=target.id
    ).first()

    if skipped:
        flash("Этот игрок уже был пропущен.", "error")
        return redirect(url_for("discover"))

    # Проверяем повторный лайк
    existing_like = Like.query.filter_by(
        sender_id=current_user.id,
        receiver_id=target.id
    ).first()

    if existing_like:
        flash("Ты уже поставил лайк этому игроку!", "error")
        return redirect(url_for("discover"))

    # Проверяем, лайкнул ли игрок нас
    mutual = Like.query.filter_by(
        sender_id=target.id,
        receiver_id=current_user.id
    ).first() is not None

    try:
        new_like = Like(
            sender_id=current_user.id,
            receiver_id=target.id
        )

        db.session.add(new_like)
        db.session.commit()

        if mutual:
            flash(
                f"У вас взаимный лайк с игроком {target.nickname}!",
                "success"
            )
        else:
            flash("Лайк отправлен!", "success")

    except Exception:
        db.session.rollback()
        app.logger.exception("Like creation failed")
        flash("Не удалось поставить лайк. Попробуй позже.", "error")

    return redirect(url_for("discover"))


# =========================================
# ПРОПУСК ИГРОКА
# =========================================

@app.route("/skip/<int:user_id>", methods=["POST"])
@login_required
def skip_player(user_id):

    target = db.session.get(User, user_id)

    if target is None:
        flash("Игрок не найден!", "error")
        return redirect(url_for("discover"))

    if target.id == current_user.id:
        flash("Нельзя пропустить самого себя!", "error")
        return redirect(url_for("discover"))

    # Нельзя пропускать уже лайкнутого игрока
    existing_like = Like.query.filter_by(
        sender_id=current_user.id,
        receiver_id=target.id
    ).first()

    if existing_like:
        flash("Ты уже поставил лайк этому игроку!", "error")
        return redirect(url_for("discover"))

    existing_skip = Skip.query.filter_by(
        sender_id=current_user.id,
        receiver_id=target.id
    ).first()

    if existing_skip:
        flash("Ты уже пропустил этого игрока!", "error")
        return redirect(url_for("discover"))

    try:
        new_skip = Skip(
            sender_id=current_user.id,
            receiver_id=target.id
        )

        db.session.add(new_skip)
        db.session.commit()

        flash("Игрок пропущен.", "success")

    except Exception:
        db.session.rollback()
        app.logger.exception("Skip creation failed")
        flash("Не удалось пропустить игрока.", "error")

    return redirect(url_for("discover"))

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

    # =====================================
    # ДОСТУПНЫЕ ЧАСОВЫЕ ПОЯСА
    # =====================================

    
    timezone_options = [
        (timezone, timezone)
        for timezone in sorted(available_timezones())
    ]


    voice_platform_options = [
        ("discord", "Discord"),
        ("vk_calls", "VK Calls"),
        ("max", "MAX"),
        ("steam", "Steam"),
        ("dota2", "Голосовой чат Dota 2"),
        ("other", "Другое"),
    ]

    # =====================================
    # СОХРАНЕНИЕ ПРОФИЛЯ
    # =====================================

    if request.method == "POST":

        raw_mmr = (request.form.get("mmr") or "").strip()
        raw_age = (request.form.get("age") or "").strip()

        # Проверяем MMR
        if raw_mmr.startswith("-"):
            flash("MMR не может быть отрицательным!", "error")
            return redirect(url_for("profile"))

        if raw_mmr and not (
            raw_mmr.isascii() and raw_mmr.isdigit()
        ):
            flash("MMR должен содержать только цифры!", "error")
            return redirect(url_for("profile"))

        # Проверяем возраст
        if raw_age and not (
            raw_age.isascii() and raw_age.isdigit()
        ):
            flash("Возраст должен содержать только цифры!", "error")
            return redirect(url_for("profile"))

        if len(raw_mmr) > 9:
            flash("Слишком большое значение MMR!", "error")
            return redirect(url_for("profile"))

        if len(raw_age) > 3:
            flash("Некорректный возраст!", "error")
            return redirect(url_for("profile"))

        try:
            mmr = int(raw_mmr) if raw_mmr else 0
            age = int(raw_age) if raw_age else None

        except ValueError:
            flash("Введите корректные числовые значения!", "error")
            return redirect(url_for("profile"))

        if age is not None and not 13 <= age <= 100:
            flash(
                "Укажите допустимый возраст от 13 до 100 лет!",
                "error"
            )
            return redirect(url_for("profile"))

        # =====================================
        # ИГРОВАЯ ИНФОРМАЦИЯ
        # =====================================

        roles = (request.form.get("roles") or "").strip()
        timezone = (request.form.get("timezone") or "").strip()
        bio = (request.form.get("bio") or "").strip()

        if len(bio) > 500:
            flash("Описание не должно превышать 500 символов!", "error")
            return redirect(url_for("profile"))

        if len(roles) > 120 or len(timezone) > 50:
            flash("Одно из полей слишком длинное!", "error")
            return redirect(url_for("profile"))

        allowed_timezones = {
            value for value, label in timezone_options
        }

        allowed_timezones.add("")

        if current_user.timezone:
            allowed_timezones.add(current_user.timezone)
        # Разрешаем сохранить старый часовой пояс,
        # пока пользователь сам его не изменит.
        

        if timezone not in allowed_timezones:
            flash("Выберите часовой пояс из списка!", "error")
            return redirect(url_for("profile"))

        has_mic = request.form.get("has_mic") == "on"

        # =====================================
        # ВРЕМЯ ИГРЫ
        # =====================================

        playtime_start = (
            request.form.get("playtime_start") or ""
        ).strip()

        playtime_end = (
            request.form.get("playtime_end") or ""
        ).strip()

        if bool(playtime_start) != bool(playtime_end):
            flash(
                "Укажите и начало, и окончание игрового времени!",
                "error"
            )
            return redirect(url_for("profile"))

        try:
            if playtime_start:
                datetime.strptime(playtime_start, "%H:%M")

            if playtime_end:
                datetime.strptime(playtime_end, "%H:%M")

        except ValueError:
            flash("Укажите корректное время!", "error")
            return redirect(url_for("profile"))

        # =====================================
        # ПЛАТФОРМА ОБЩЕНИЯ
        # =====================================

        voice_platform = (
            request.form.get("voice_platform") or ""
        ).strip()

        allowed_platforms = {
            "",
            "discord",
            "vk_calls",
            "max",
            "steam",
            "dota2",
            "other",
        }

        if voice_platform not in allowed_platforms:
            flash("Неизвестная платформа общения!", "error")
            return redirect(url_for("profile"))

        voice_platform_other = (
            request.form.get("voice_platform_other") or ""
        ).strip()

        if len(voice_platform_other) > 50:
            flash("Название платформы слишком длинное!", "error")
            return redirect(url_for("profile"))

        if voice_platform == "other" and not voice_platform_other:
            flash("Укажите название другой платформы!", "error")
            return redirect(url_for("profile"))

        if voice_platform != "other":
            voice_platform_other = None

        # =====================================
        # КОНТАКТЫ
        # =====================================

        telegram = (request.form.get("telegram") or "").strip()
        discord = (request.form.get("discord") or "").strip()
        max_contact = (request.form.get("max_contact") or "").strip()

        vk_calls_contact = (
            request.form.get("vk_calls_contact") or ""
        ).strip()

        steam_contact = (
            request.form.get("steam_contact") or ""
        ).strip()

        other_contact = (
            request.form.get("other_contact") or ""
        ).strip()

        contacts = [
            telegram,
            discord,
            max_contact,
            vk_calls_contact,
            steam_contact,
            other_contact,
        ]

        if any(len(contact) > 255 for contact in contacts):
            flash("Контакт не должен превышать 255 символов!", "error")
            return redirect(url_for("profile"))

        # =====================================
        # ОБНОВЛЯЕМ ПОЛЬЗОВАТЕЛЯ
        # =====================================

        current_user.mmr = mmr
        current_user.age = age
        current_user.roles = roles
        current_user.bio = bio or None
        current_user.timezone = timezone or None
        current_user.has_mic = has_mic
        current_user.playtime_start = playtime_start or None
        current_user.playtime_end = playtime_end or None
        current_user.playtime = (
            (request.form.get("playtime") or "").strip() or None
        )

        current_user.voice_platform = voice_platform or None
        current_user.voice_platform_other = voice_platform_other

        # Шифруем контакты
        current_user.telegram = encrypt_data(telegram)
        current_user.discord = encrypt_data(discord)
        current_user.max_contact = encrypt_data(max_contact)
        current_user.vk_calls_contact = encrypt_data(vk_calls_contact)
        current_user.steam_contact = encrypt_data(steam_contact)
        current_user.other_contact = encrypt_data(other_contact)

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

    # =====================================
    # ЗАГРУЗКА И РАСШИФРОВКА КОНТАКТОВ
    # =====================================

    decrypt_errors = []

    def safe_decrypt(value, field_name):
        try:
            return decrypt_data(value)

        except (InvalidTag, ValueError):
            app.logger.exception(
                "Unable to decrypt %s for user_id=%s",
                field_name,
                current_user.id
            )

            decrypt_errors.append(field_name)
            return None

    decrypted_tg = safe_decrypt(
        current_user.telegram, "telegram"
    )

    decrypted_ds = safe_decrypt(
        current_user.discord, "discord"
    )

    decrypted_max = safe_decrypt(
        current_user.max_contact, "max_contact"
    )

    decrypted_vk = safe_decrypt(
        current_user.vk_calls_contact, "vk_calls_contact"
    )

    decrypted_steam = safe_decrypt(
        current_user.steam_contact, "steam_contact"
    )

    decrypted_other = safe_decrypt(
        current_user.other_contact, "other_contact"
    )

    if decrypt_errors:
        flash(
            "Некоторые контакты не удалось расшифровать. "
            "Проверьте ключ шифрования.",
            "error"
        )

    # Сохраняем старые значения часового пояса
    # в выпадающем списке, не теряя данные.
    known_timezones = {
        value for value, label in timezone_options
    }

    
    return render_template(
        "profile.html",

        decrypted_tg=decrypted_tg,
        decrypted_ds=decrypted_ds,
        decrypted_max=decrypted_max,
        decrypted_vk=decrypted_vk,
        decrypted_steam=decrypted_steam,
        decrypted_other=decrypted_other,

        timezone_options=timezone_options,
        voice_platform_options=voice_platform_options,
    )

# =====================================
# ЗАГРУЗКА ОБЛОЖКИ ПРОФИЛЯ
# =====================================

@app.route("/profile/cover", methods=["POST"])
@login_required
def upload_profile_cover():

    uploaded_file = request.files.get("cover_file")

    if not uploaded_file or not uploaded_file.filename:
        flash("Выбери фотографию или видео!", "error")
        return redirect(url_for("profile"))

    extension = Path(uploaded_file.filename).suffix.lower()

    if extension not in (
        ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS
    ):
        flash("Неподдерживаемый формат файла!", "error")
        return redirect(url_for("profile"))

    max_size = (
        MAX_IMAGE_SIZE
        if extension in ALLOWED_IMAGE_EXTENSIONS
        else MAX_VIDEO_SIZE
    )

    file_data = uploaded_file.stream.read(max_size + 1)

    if not file_data:
        flash("Файл пустой!", "error")
        return redirect(url_for("profile"))

    if len(file_data) > max_size:
        flash("Файл слишком большой!", "error")
        return redirect(url_for("profile"))

    try:
        media_type = validate_profile_media(file_data, extension)

    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("profile"))

    PROFILE_UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    new_filename = f"{uuid.uuid4().hex}{extension}"
    new_file_path = PROFILE_UPLOAD_DIR / new_filename

    old_filename = current_user.cover_filename

    try:
        with new_file_path.open("xb") as file:
            file.write(file_data)

        current_user.cover_filename = new_filename
        current_user.cover_media_type = media_type

        db.session.commit()

    except Exception:
        db.session.rollback()
        new_file_path.unlink(missing_ok=True)

        app.logger.exception("Profile cover upload failed")

        flash("Не удалось сохранить обложку.", "error")
        return redirect(url_for("profile"))

    if old_filename and old_filename != new_filename:
        if Path(old_filename).name == old_filename:
            old_file_path = PROFILE_UPLOAD_DIR / old_filename
            old_file_path.unlink(missing_ok=True)

    flash("Обложка успешно обновлена!", "success")

    return redirect(url_for("profile"))


# =====================================
# ПРОСМОТР ОБЛОЖКИ
# =====================================

@app.route("/media/profile/<int:user_id>")
@login_required
def profile_cover(user_id):

    user = db.session.get(User, user_id)

    if user is None or not user.cover_filename:
        abort(404)

    if Path(user.cover_filename).name != user.cover_filename:
        abort(404)

    return send_from_directory(
        PROFILE_UPLOAD_DIR,
        user.cover_filename,
        conditional=True
    )


# =====================================
# ЗАПУСК ПРИЛОЖЕНИЯ
# =====================================

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(
        host=os.getenv("APP_HOST", "127.0.0.1"),
        port=int(os.getenv("APP_PORT", "8080")),
        debug=False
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
